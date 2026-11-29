# Portable soundboard logic. Must not include any ESP-IDF headers: the same
# sources are compiled natively by tests/CMakeLists.txt.
set(SB_CORE_SRCS
    src/sb_gesture.c
    src/sb_random.c
    src/sb_index.c
    src/sb_led.c
    src/sb_lamp.c
    src/sb_power.c
    src/sb_audio.c
    src/sb_controller.c
)

if(ESP_PLATFORM)
    idf_component_register(SRCS ${SB_CORE_SRCS} INCLUDE_DIRS include)
else()
    add_library(sb_core STATIC ${SB_CORE_SRCS})
    target_include_directories(sb_core PUBLIC include)
endif()
