#include <string.h>

#include "harness.h"
#include "sb_index.h"

static sb_index_entry_t storage[SB_INDEX_MAX_FILES];

static void test_name_filter(void)
{
    CHECK(sb_index_name_eligible("airhorn.mp3"));
    CHECK(sb_index_name_eligible("AIRHORN.MP3"));
    CHECK(sb_index_name_eligible("Mixed.Mp3"));
    CHECK(sb_index_name_eligible("a.mp3"));
    CHECK(sb_index_name_eligible("my long sound name with spaces.mp3"));
    CHECK(sb_index_name_eligible("caf\xc3\xa9 \xe2\x99\xab.mp3")); /* UTF-8 */
    CHECK(sb_index_name_eligible("two.dots.mp3"));

    CHECK(!sb_index_name_eligible(".mp3"));
    CHECK(!sb_index_name_eligible("mp3"));
    CHECK(!sb_index_name_eligible(".hidden.mp3"));
    CHECK(!sb_index_name_eligible("._airhorn.mp3")); /* macOS resource fork */
    CHECK(!sb_index_name_eligible("song.mp3.txt"));
    CHECK(!sb_index_name_eligible("song.wav"));
    CHECK(!sb_index_name_eligible("song.mp4"));
    CHECK(!sb_index_name_eligible("song.mp33"));
    CHECK(!sb_index_name_eligible("song."));
    CHECK(!sb_index_name_eligible(""));
    CHECK(!sb_index_name_eligible(NULL));
}

static void test_attrs_filter(void)
{
    sb_index_t idx;
    sb_index_init(&idx, storage, SB_INDEX_MAX_FILES);
    CHECK_EQ(sb_index_add(&idx, "dir.mp3", SB_FILE_ATTR_DIR), SB_INDEX_IGNORED);
    CHECK_EQ(sb_index_add(&idx, "hidden.mp3", SB_FILE_ATTR_HIDDEN), SB_INDEX_IGNORED);
    CHECK_EQ(sb_index_add(&idx, "sys.mp3", SB_FILE_ATTR_SYSTEM), SB_INDEX_IGNORED);
    CHECK_EQ(sb_index_add(&idx, "notes.txt", 0), SB_INDEX_IGNORED);
    CHECK_EQ(sb_index_add(&idx, "ok.mp3", 0), SB_INDEX_ADDED);
    CHECK_EQ(idx.count, 1);
    CHECK_EQ(idx.ignored, 4);
}

static void test_empty_one_multiple_sorted(void)
{
    sb_index_t idx;
    sb_index_init(&idx, storage, SB_INDEX_MAX_FILES);
    CHECK_EQ(idx.count, 0);
    CHECK(sb_index_name(&idx, 0) == NULL);

    CHECK_EQ(sb_index_add(&idx, "surprise.mp3", 0), SB_INDEX_ADDED);
    CHECK_EQ(idx.count, 1);
    CHECK(strcmp(sb_index_name(&idx, 0), "surprise.mp3") == 0);

    CHECK_EQ(sb_index_add(&idx, "applause.mp3", 0), SB_INDEX_ADDED);
    CHECK_EQ(sb_index_add(&idx, "airhorn.mp3", 0), SB_INDEX_ADDED);
    sb_index_sort(&idx);
    CHECK_EQ(idx.count, 3);
    CHECK(strcmp(sb_index_name(&idx, 0), "airhorn.mp3") == 0);
    CHECK(strcmp(sb_index_name(&idx, 1), "applause.mp3") == 0);
    CHECK(strcmp(sb_index_name(&idx, 2), "surprise.mp3") == 0);
    CHECK(sb_index_name(&idx, 3) == NULL);

    sb_index_clear(&idx);
    CHECK_EQ(idx.count, 0);
}

static void test_bounded_to_capacity(void)
{
    sb_index_t idx;
    char name[32];
    unsigned i;
    sb_index_init(&idx, storage, SB_INDEX_MAX_FILES);
    for (i = 0; i < SB_INDEX_MAX_FILES + 25; i++) {
        snprintf(name, sizeof name, "f%04u.mp3", i);
        sb_index_add(&idx, name, 0);
    }
    CHECK_EQ(idx.count, SB_INDEX_MAX_FILES);
    CHECK_EQ(idx.overflow, 25);
    CHECK_EQ(sb_index_add(&idx, "one-more.mp3", 0), SB_INDEX_FULL);

    /* A smaller caller-supplied capacity is honoured too. */
    sb_index_init(&idx, storage, 2);
    CHECK_EQ(sb_index_add(&idx, "a.mp3", 0), SB_INDEX_ADDED);
    CHECK_EQ(sb_index_add(&idx, "b.mp3", 0), SB_INDEX_ADDED);
    CHECK_EQ(sb_index_add(&idx, "c.mp3", 0), SB_INDEX_FULL);

    sb_index_init(&idx, NULL, 10);
    CHECK_EQ(sb_index_add(&idx, "a.mp3", 0), SB_INDEX_FULL);
}

static void test_name_length_bound(void)
{
    sb_index_t idx;
    char name[SB_INDEX_NAME_MAX + 8];
    sb_index_init(&idx, storage, SB_INDEX_MAX_FILES);

    /* Longest storable name: NAME_MAX-1 bytes. */
    memset(name, 'x', sizeof name);
    memcpy(name + SB_INDEX_NAME_MAX - 1 - 4, ".mp3", 5);
    CHECK_EQ(strlen(name), SB_INDEX_NAME_MAX - 1);
    CHECK_EQ(sb_index_add(&idx, name, 0), SB_INDEX_ADDED);
    CHECK_EQ(strlen(sb_index_name(&idx, 0)), SB_INDEX_NAME_MAX - 1);

    memset(name, 'y', sizeof name);
    memcpy(name + SB_INDEX_NAME_MAX - 4, ".mp3", 5);
    CHECK_EQ(strlen(name), SB_INDEX_NAME_MAX);
    CHECK_EQ(sb_index_add(&idx, name, 0), SB_INDEX_NAME_TOO_LONG);
    CHECK_EQ(idx.count, 1);
    CHECK_EQ(idx.name_too_long, 1);
}

int main(void)
{
    RUN(test_name_filter);
    RUN(test_attrs_filter);
    RUN(test_empty_one_multiple_sorted);
    RUN(test_bounded_to_capacity);
    RUN(test_name_length_bound);
    DONE();
}
