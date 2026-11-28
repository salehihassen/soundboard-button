/*
 * Bounded index of playable files in the sounds/ folder.
 *
 * Eligible: regular files whose name ends in ".mp3" (any case), does not
 * start with '.', and is not flagged hidden/system by the filesystem.
 * Names are stored as UTF-8 bytes; spaces and long names are fine up to
 * SB_INDEX_NAME_MAX-1 bytes. At most `capacity` entries are kept; extra
 * files are counted and ignored rather than overflowing memory.
 */
#ifndef SB_INDEX_H
#define SB_INDEX_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define SB_INDEX_MAX_FILES 1000u
#define SB_INDEX_NAME_MAX 256u /* bytes including NUL; FAT LFN max is 255 UTF-16 units */

#define SB_FILE_ATTR_DIR 0x01u
#define SB_FILE_ATTR_HIDDEN 0x02u
#define SB_FILE_ATTR_SYSTEM 0x04u

typedef struct {
    char name[SB_INDEX_NAME_MAX];
} sb_index_entry_t;

typedef struct {
    sb_index_entry_t *entries; /* caller-owned storage, `capacity` long */
    uint32_t capacity;
    uint32_t count;
    uint32_t ignored;        /* not an eligible mp3 (dirs, hidden, other types) */
    uint32_t name_too_long;  /* eligible but name exceeds SB_INDEX_NAME_MAX-1 */
    uint32_t overflow;       /* eligible but index already full */
} sb_index_t;

typedef enum {
    SB_INDEX_ADDED = 0,
    SB_INDEX_IGNORED,
    SB_INDEX_NAME_TOO_LONG,
    SB_INDEX_FULL,
} sb_index_result_t;

void sb_index_init(sb_index_t *idx, sb_index_entry_t *storage, uint32_t capacity);
void sb_index_clear(sb_index_t *idx);

/* Name-only eligibility (extension and dot-file rule). */
bool sb_index_name_eligible(const char *name);

sb_index_result_t sb_index_add(sb_index_t *idx, const char *name, uint32_t attrs);

/* Sort by byte order so selection does not depend on directory order. */
void sb_index_sort(sb_index_t *idx);

const char *sb_index_name(const sb_index_t *idx, uint32_t i);

#ifdef __cplusplus
}
#endif

#endif
