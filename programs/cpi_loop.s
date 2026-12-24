# Two loops and a function call: stalls and flushes together.
# cycles = retired + 4 + stalls + 2 * taken (see cpi_straight.s)
#
# By hand:
#   retired: 3 setup + 4 * 4 fill + 1 + 4 * 5 sum + JAL + ADD + RET + ECALL = 44
#   stalls:  one in each of the 4 sum rounds                                =  4
#   taken:   3 fill + 3 sum (the last BNE of a loop falls through) + JAL + RET = 8
#   44 + 4 + 4 + 2 * 8 = 68
# hand count: cycles=68 retired=44
# expect: a0=20 s0=0x10000 t0=0 0x10000=4 0x10004=3 0x10008=2 0x1000c=1
    li   s0, 0x10000
    li   t0, 4
    li   a0, 0
fill:
    sw   t0, 0(s0)
    addi s0, s0, 4
    addi t0, t0, -1
    bne  t0, zero, fill
    li   t0, 4
sum:
    addi s0, s0, -4
    lw   t1, 0(s0)
    add  a0, a0, t1
    addi t0, t0, -1
    bne  t0, zero, sum
    jal  double
    ecall
double:
    add  a0, a0, a0
    ret
