#define _LARGEFILE64_SOURCE
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include "zlib.h"

int main(int argc, char **argv) {
    alarm(3);
    if (argc != 2) return 64;
    const unsigned char first[] = "synthetic-";
    const unsigned char second[] = "payload";
    const unsigned char combined[] = "synthetic-payload";
    unsigned long first_crc = crc32(0, first, sizeof(first) - 1);
    unsigned long second_crc = crc32(0, second, sizeof(second) - 1);
    unsigned long expected = crc32(0, combined, sizeof(combined) - 1);
    assert(crc32_combine64(first_crc, second_crc, sizeof(second) - 1) == expected);
    assert(crc32_combine_op(first_crc, second_crc,
        crc32_combine_gen64(sizeof(second) - 1)) == expected);
    if (strcmp(argv[1], "combine-negative") == 0) {
        assert(crc32_combine64(first_crc, second_crc, -1) == 0);
    } else if (strcmp(argv[1], "generate-negative") == 0) {
        assert(crc32_combine_gen64(-1) == 0);
    } else if (strcmp(argv[1], "combine-minimum") == 0) {
        assert(crc32_combine64(first_crc, second_crc, INT64_MIN) == 0);
    } else if (strcmp(argv[1], "generate-minimum") == 0) {
        assert(crc32_combine_gen64(INT64_MIN) == 0);
    } else {
        return 64;
    }
    printf("{\"status\":\"PASS\",\"case\":\"%s\"}\n", argv[1]);
    return 0;
}