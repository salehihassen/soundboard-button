#include "sb_index.h"

#include <stdlib.h>
#include <string.h>

void sb_index_init(sb_index_t *idx, sb_index_entry_t *storage, uint32_t capacity)
{
    idx->entries = storage;
    idx->capacity = storage ? capacity : 0;
    sb_index_clear(idx);
}

void sb_index_clear(sb_index_t *idx)
{
    idx->count = 0;
    idx->ignored = 0;
    idx->name_too_long = 0;
    idx->overflow = 0;
}

static char ascii_lower(char c)
{
    return (c >= 'A' && c <= 'Z') ? (char)(c - 'A' + 'a') : c;
}

bool sb_index_name_eligible(const char *name)
{
    static const char ext[] = ".mp3";
    size_t len;
    size_t i;

    if (name == NULL || name[0] == '\0' || name[0] == '.') {
        return false;
    }
    len = strlen(name);
    if (len <= sizeof(ext) - 1) {
        return false;
    }
    for (i = 0; i < sizeof(ext) - 1; i++) {
        if (ascii_lower(name[len - (sizeof(ext) - 1) + i]) != ext[i]) {
            return false;
        }
    }
    return true;
}

sb_index_result_t sb_index_add(sb_index_t *idx, const char *name, uint32_t attrs)
{
    size_t len;

    if ((attrs & (SB_FILE_ATTR_DIR | SB_FILE_ATTR_HIDDEN | SB_FILE_ATTR_SYSTEM)) != 0 ||
        !sb_index_name_eligible(name)) {
        idx->ignored++;
        return SB_INDEX_IGNORED;
    }
    len = strlen(name);
    if (len >= SB_INDEX_NAME_MAX) {
        idx->name_too_long++;
        return SB_INDEX_NAME_TOO_LONG;
    }
    if (idx->count >= idx->capacity) {
        idx->overflow++;
        return SB_INDEX_FULL;
    }
    memcpy(idx->entries[idx->count].name, name, len + 1);
    idx->count++;
    return SB_INDEX_ADDED;
}

static int entry_cmp(const void *a, const void *b)
{
    return strcmp(((const sb_index_entry_t *)a)->name, ((const sb_index_entry_t *)b)->name);
}

void sb_index_sort(sb_index_t *idx)
{
    if (idx->count > 1) {
        qsort(idx->entries, idx->count, sizeof(idx->entries[0]), entry_cmp);
    }
}

const char *sb_index_name(const sb_index_t *idx, uint32_t i)
{
    return (i < idx->count) ? idx->entries[i].name : NULL;
}
