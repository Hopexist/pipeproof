# expect: a0=1 cause=illegal
    li   a0, 1
    .word 0xffffffff
    li   a0, 2
