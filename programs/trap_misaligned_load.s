# expect: a0=1 cause=lw
    li   a0, 1
    li   t0, 0x10002
    lw   a0, 0(t0)
    li   a0, 2
