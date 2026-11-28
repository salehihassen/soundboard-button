#include "storage.h"

#include <stdio.h>
#include <string.h>

#include "driver/sdspi_host.h"
#include "driver/spi_common.h"
#include "esp_check.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_vfs_fat.h"
#include "ff.h"
#include "diskio_sdmmc.h" /* after ff.h: needs BYTE */
#include "sdkconfig.h"
#include "sdmmc_cmd.h"

#include "pinmap.h"

/* Upper bound on directory entries examined per scan (eligible or not), so a
 * folder full of junk cannot stall the player task indefinitely. */
#define SCAN_MAX_ENTRIES 10000u

static const char *TAG = "storage";

static sdmmc_card_t *s_card;
static sb_index_t s_index;
static bool s_favorite;
static bool s_bus_ready;

esp_err_t storage_init(void)
{
    const spi_bus_config_t bus = {
        .mosi_io_num = SB_PIN_SD_MOSI,
        .miso_io_num = SB_PIN_SD_MISO,
        .sclk_io_num = SB_PIN_SD_SCK,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
        .max_transfer_sz = 4096,
    };
    ESP_RETURN_ON_ERROR(spi_bus_initialize(SPI2_HOST, &bus, SDSPI_DEFAULT_DMA), TAG, "spi bus");
    s_bus_ready = true;

    /* 1000 x 256 B = 256 KiB: prefer PSRAM, degrade capacity if absent. */
    uint32_t cap = SB_INDEX_MAX_FILES;
    sb_index_entry_t *buf = heap_caps_calloc(cap, sizeof(*buf), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    while (buf == NULL && cap > 16) {
        cap /= 2;
        buf = heap_caps_calloc(cap, sizeof(*buf), MALLOC_CAP_8BIT);
    }
    ESP_RETURN_ON_FALSE(buf != NULL, ESP_ERR_NO_MEM, TAG, "index alloc");
    if (cap < SB_INDEX_MAX_FILES) {
        ESP_LOGW(TAG, "no PSRAM: index limited to %lu files", (unsigned long)cap);
    }
    sb_index_init(&s_index, buf, cap);
    return ESP_OK;
}

bool storage_mounted(void)
{
    return s_card != NULL;
}

bool storage_card_responding(void)
{
    return s_card != NULL && sdmmc_get_status(s_card) == ESP_OK;
}

esp_err_t storage_mount(void)
{
    if (s_card != NULL) {
        return ESP_OK;
    }
    ESP_RETURN_ON_FALSE(s_bus_ready, ESP_ERR_INVALID_STATE, TAG, "bus");

    sdmmc_host_t host = SDSPI_HOST_DEFAULT();
    host.slot = SPI2_HOST;
    host.max_freq_khz = CONFIG_SB_SD_SPI_FREQ_KHZ;

    sdspi_device_config_t slot = SDSPI_DEVICE_CONFIG_DEFAULT();
    slot.gpio_cs = SB_PIN_SD_CS;
    slot.host_id = SPI2_HOST;

    const esp_vfs_fat_sdmmc_mount_config_t mount = {
        .format_if_mount_failed = false, /* never write to the user's card */
        .max_files = 2,
        .allocation_unit_size = 0,
        .disk_status_check_enable = true, /* open() fails fast after removal */
    };
    esp_err_t err = esp_vfs_fat_sdspi_mount(STORAGE_MOUNT_POINT, &host, &slot, &mount, &s_card);
    if (err != ESP_OK) {
        s_card = NULL;
        ESP_LOGW(TAG, "mount failed: %s", esp_err_to_name(err));
        return err;
    }
    sdmmc_card_print_info(stdout, s_card);
    return ESP_OK;
}

void storage_unmount(void)
{
    if (s_card == NULL) {
        return;
    }
    esp_err_t err = esp_vfs_fat_sdcard_unmount(STORAGE_MOUNT_POINT, s_card);
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "unmount: %s", esp_err_to_name(err));
    }
    s_card = NULL;
    sb_index_clear(&s_index);
    s_favorite = false;
    ESP_LOGI(TAG, "unmounted");
}

static uint32_t attrs_of(const FILINFO *fno)
{
    uint32_t a = 0;
    if (fno->fattrib & AM_DIR) {
        a |= SB_FILE_ATTR_DIR;
    }
    if (fno->fattrib & AM_HID) {
        a |= SB_FILE_ATTR_HIDDEN;
    }
    if (fno->fattrib & AM_SYS) {
        a |= SB_FILE_ATTR_SYSTEM;
    }
    return a;
}

esp_err_t storage_scan(void)
{
    char path[24]; /* "N:/favorite.mp3" or "N:/sounds" */
    FF_DIR dir;
    FILINFO fno;
    FRESULT fr;
    uint32_t seen = 0;

    ESP_RETURN_ON_FALSE(s_card != NULL, ESP_ERR_INVALID_STATE, TAG, "not mounted");
    sb_index_clear(&s_index);
    BYTE pdrv = ff_diskio_get_pdrv_card(s_card);

    /* Use FatFs directly: readdir() through VFS does not expose the
     * hidden/system attributes. */
    snprintf(path, sizeof path, "%u:/" STORAGE_FAVORITE, (unsigned)pdrv);
    fr = f_stat(path, &fno);
    s_favorite = (fr == FR_OK) && !(fno.fattrib & AM_DIR);

    snprintf(path, sizeof path, "%u:/" STORAGE_SOUNDS_DIR, (unsigned)pdrv);
    fr = f_opendir(&dir, path);
    if (fr == FR_OK) {
        while (seen < SCAN_MAX_ENTRIES) {
            fr = f_readdir(&dir, &fno);
            if (fr != FR_OK || fno.fname[0] == '\0') {
                break;
            }
            seen++;
            sb_index_add(&s_index, fno.fname, attrs_of(&fno));
        }
        f_closedir(&dir);
        sb_index_sort(&s_index);
    } else if (fr != FR_NO_PATH && fr != FR_NO_FILE) {
        ESP_LOGW(TAG, "opendir %s: FRESULT %d", path, (int)fr);
    }

    ESP_LOGI(TAG, "scan: %lu sounds, favorite %s; ignored %lu, name too long %lu, over limit %lu%s",
             (unsigned long)s_index.count, s_favorite ? "present" : "absent",
             (unsigned long)s_index.ignored, (unsigned long)s_index.name_too_long,
             (unsigned long)s_index.overflow, seen >= SCAN_MAX_ENTRIES ? " (scan truncated)" : "");
    if (fr != FR_OK && fr != FR_NO_PATH && fr != FR_NO_FILE) {
        return ESP_FAIL;
    }
    return ESP_OK;
}

const sb_index_t *storage_index(void)
{
    return &s_index;
}

bool storage_favorite_present(void)
{
    return s_favorite;
}

bool storage_sound_path(uint32_t i, char *out, size_t out_len)
{
    const char *name = sb_index_name(&s_index, i);
    if (name == NULL) {
        return false;
    }
    int n = snprintf(out, out_len, STORAGE_MOUNT_POINT "/" STORAGE_SOUNDS_DIR "/%s", name);
    return n > 0 && (size_t)n < out_len;
}

void storage_favorite_path(char *out, size_t out_len)
{
    snprintf(out, out_len, STORAGE_MOUNT_POINT "/" STORAGE_FAVORITE);
}
