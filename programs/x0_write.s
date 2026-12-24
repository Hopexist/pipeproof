# A write to x0 is dropped. Reading x0 right after must give 0, never a forwarded value.
# expect: zero=0 a0=0 a1=0 a2=0 a3=0 a4=5 a5=0
    li   s0, 0x10000
    li   t0, -1
    sw   t0, 0(s0)
    sw   t0, 4(s0)
    addi zero, zero, 7
    mv   a0, zero           # one instruction later
    add  a1, zero, zero     # two later
    lw   zero, 0(s0)
    add  a2, zero, zero     # and no load-use stall for x0
    add  a3, zero, zero
    lui  zero, 0xfffff
    addi a4, zero, 5
    addi zero, zero, 9
    sw   zero, 4(s0)        # as store data
    lw   a5, 4(s0)
    ecall
