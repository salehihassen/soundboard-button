idf_component_register(
    SRCS
        "main.c"
        "board.c"
        "input.c"
        "led.c"
        "lamp.c"
        "audio_out.c"
        "power_sense.c"
        "storage.c"
        "player.c"
    INCLUDE_DIRS "."
    PRIV_REQUIRES
        sb_core
        esp_driver_gpio
        esp_driver_i2s
        esp_driver_ledc
        esp_driver_sdspi
        esp_driver_spi
        esp_adc
        esp_psram
        esp_timer
        fatfs
        sdmmc
        vfs
)

target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Werror)

# pinmap.h is generated from hardware/pinmap.json and checked in; refuse to
# build if it is stale. Re-runs when either file changes.
set(_root ${CMAKE_CURRENT_LIST_DIR}/../..)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
    ${_root}/hardware/pinmap.json ${CMAKE_CURRENT_LIST_DIR}/pinmap.h)
idf_build_get_property(_python PYTHON)
execute_process(
    COMMAND ${_python} ${_root}/scripts/gen_pinmap_header.py --check
    RESULT_VARIABLE _pinmap_rc
    OUTPUT_QUIET)
if(NOT _pinmap_rc EQUAL 0)
    message(FATAL_ERROR "firmware/main/pinmap.h is stale: run scripts/gen_pinmap_header.py")
endif()
