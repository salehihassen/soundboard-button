cmake_minimum_required(VERSION 3.16)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
# Only build main and what it depends on: keeps Wi-Fi/BT/802.15.4 out of the image.
idf_build_set_property(MINIMAL_BUILD ON)
project(soundboard)
