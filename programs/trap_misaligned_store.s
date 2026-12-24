# expect: a0=1 cause=sh
    li   a0, 1
    li   t0, 0x10001
    sh   a0, 0(t0)
    li   a0, 2
