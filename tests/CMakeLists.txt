# Host unit tests for firmware/components/sb_core (portable C, no ESP-IDF).
#   cmake -S tests -B tests/build -G Ninja && cmake --build tests/build && ctest --test-dir tests/build
cmake_minimum_required(VERSION 3.16)
project(soundboard_host_tests C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

option(SB_SANITIZE "Build tests with ASan + UBSan" ON)

set(REPO_ROOT ${CMAKE_CURRENT_SOURCE_DIR}/..)
add_subdirectory(${REPO_ROOT}/firmware/components/sb_core ${CMAKE_BINARY_DIR}/sb_core)

set(SB_WARNINGS -Wall -Wextra -Wpedantic -Wshadow -Wconversion -Wno-sign-conversion -Werror)
target_compile_options(sb_core PRIVATE ${SB_WARNINGS})
if(SB_SANITIZE)
    set(SB_SAN -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer)
    target_compile_options(sb_core PRIVATE ${SB_SAN})
    target_link_options(sb_core PUBLIC ${SB_SAN})
endif()

enable_testing()

foreach(t gesture random index power audio controller lamp)
    add_executable(test_${t} test_${t}.c)
    target_link_libraries(test_${t} PRIVATE sb_core)
    target_compile_options(test_${t} PRIVATE -Wall -Wextra -Werror)
    if(SB_SANITIZE)
        target_compile_options(test_${t} PRIVATE ${SB_SAN})
    endif()
    add_test(NAME ${t} COMMAND test_${t})
endforeach()

# sb_core must stay free of ESP-IDF / FreeRTOS includes.
add_test(NAME sb_core_is_portable
    COMMAND ${CMAKE_COMMAND} -DDIR=${REPO_ROOT}/firmware/components/sb_core
            -P ${CMAKE_CURRENT_SOURCE_DIR}/check_portable.cmake)

# firmware/main/pinmap.h must match hardware/pinmap.json.
find_package(Python3 COMPONENTS Interpreter REQUIRED)
add_test(NAME pinmap_header_fresh
    COMMAND ${Python3_EXECUTABLE} ${REPO_ROOT}/scripts/gen_pinmap_header.py --check)
