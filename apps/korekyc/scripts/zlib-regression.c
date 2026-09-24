#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "gzguts.h"

static int stalled_write(void) {
    int descriptors[2];
    unsigned char filler[4096] = {0};
    unsigned char input[1024 * 1024];
    uint32_t state = 0x12345678;
    assert(pipe(descriptors) == 0);
    assert(fcntl(descriptors[1], F_SETFL, O_NONBLOCK) == 0);
    while (write(descriptors[1], filler, sizeof(filler)) > 0) {}
    assert(errno == EAGAIN);
    for (size_t index = 0; index < sizeof(input); index++) {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        input[index] = (unsigned char)state;
    }
    gzFile stream = gzdopen(descriptors[1], "wN");
    assert(stream != NULL);
    assert(gzbuffer(stream, 1024) == 0);
    int written = gzwrite(stream, input, sizeof(input));
    assert(written >= 0 && written < (int)sizeof(input));
    gz_statep internal = (gz_statep)stream;
    int reset = internal->strm.avail_in == 0 && internal->strm.next_in == internal->in;
    if (reset) (void)gzprintf(stream, "%s", "synthetic-follow-up");
    (void)gzclose(stream);
    close(descriptors[0]);
    return reset ? 0 : 42;
}

int main(int argc, char **argv) {
    alarm(5);
    if (argc == 2 && strcmp(argv[1], "stalled-write") == 0) return stalled_write();
    assert(crc32_combine64(1, 2, -1) == 0);
    assert(crc32_combine_gen64(-1) == 0);
    assert(crc32_combine64(1, 2, INT64_MIN) == 0);
    assert(crc32_combine_gen64(INT64_MIN) == 0);
    const unsigned char first[] = "synthetic-";
    const unsigned char second[] = "payload";
    const unsigned char combined[] = "synthetic-payload";
    assert(crc32_combine64(crc32(0, first, sizeof(first) - 1),
        crc32(0, second, sizeof(second) - 1), sizeof(second) - 1) ==
        crc32(0, combined, sizeof(combined) - 1));
    assert(stalled_write() == 0);
    printf("{\"status\":\"PASS\",\"zlibVersion\":\"%s\",\"negativeCrcLength\":\"REJECTED\",\"stalledWrite\":\"RESET\"}\n", zlibVersion());
    return 0;
}