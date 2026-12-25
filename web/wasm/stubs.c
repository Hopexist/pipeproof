/* Verilator's runtime names these, but one thread never needs them. Threads would need HTTP headers that
   GitHub Pages cannot send, so the build must not use -pthread. */
int pthread_getaffinity_np(void *thread, unsigned long size, void *set) { return -1; }
int pthread_setaffinity_np(void *thread, unsigned long size, const void *set) { return -1; }
int sched_getcpu(void) { return 0; }
