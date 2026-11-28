/*
 * microSD over SPI + FAT. Only ever opens files for reading and never
 * formats: format_if_mount_failed = false. All calls must come from the
 * player task (filesystem access is serialised there).
 */
#pragma once

#include <stdbool.h>

#include "esp_err.h"
#include "sb_index.h"

#define STORAGE_MOUNT_POINT "/sdcard"
#define STORAGE_SOUNDS_DIR "sounds"
#define STORAGE_FAVORITE "favorite.mp3"
#define STORAGE_PATH_MAX (sizeof(STORAGE_MOUNT_POINT "/" STORAGE_SOUNDS_DIR "/") + SB_INDEX_NAME_MAX)

/* One-time SPI bus + index buffer setup. */
esp_err_t storage_init(void);

esp_err_t storage_mount(void);
void storage_unmount(void);
bool storage_mounted(void);

/* Ask the mounted card for its status (CMD13); false if it stopped answering. */
bool storage_card_responding(void);

/* Rebuild the index of sounds/ and re-check favorite.mp3. */
esp_err_t storage_scan(void);

const sb_index_t *storage_index(void);
bool storage_favorite_present(void);

/* Build "/sdcard/sounds/<name>" or "/sdcard/favorite.mp3". */
bool storage_sound_path(uint32_t i, char *out, size_t out_len);
void storage_favorite_path(char *out, size_t out_len);
