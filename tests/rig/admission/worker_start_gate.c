/* Test-only Linux/glibc startup barrier. lobo sees no hook or new option. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

__attribute__((constructor))
static void hold_worker(int argc, char **argv, char **envp) {
    (void)envp;
    const char *dir = getenv("LOBO_TEST_START_GATE");
    if (!dir)
        return;
    int worker = 0;
    for (int i = 1; i + 1 < argc; ++i) {
        if (strcmp(argv[i], "--worker") == 0) {
            worker = atoi(argv[i + 1]);
            break;
        }
    }
    if (worker != 1 && worker != 2)
        return;

    int d = open(dir, O_RDONLY | O_DIRECTORY);
    if (d < 0)
        _exit(90);
    char name[32];
    snprintf(name, sizeof name, "worker-%d", worker);
    int marker = openat(d, name, O_WRONLY | O_CREAT | O_EXCL, 0600);
    if (marker < 0 || dprintf(marker, "%ld\n", (long)getpid()) < 0 || close(marker) != 0)
        _exit(91);

    if (worker == 1) {
        struct timespec start, now, pause = {0, 10000000L};
        if (clock_gettime(CLOCK_MONOTONIC, &start) != 0)
            _exit(92);
        for (;;) {
            if (faccessat(d, "release", F_OK, 0) == 0)
                break;
            if (errno != ENOENT || clock_gettime(CLOCK_MONOTONIC, &now) != 0 ||
                now.tv_sec - start.tv_sec >= 12)
                _exit(92);
            nanosleep(&pause, NULL);
        }
    }
    close(d);
}
