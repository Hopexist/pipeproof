# Loads whose result is needed at once, later, or never.
# cycles = retired + 4 + stalls + 2 * taken (see cpi_straight.s)
#
# By hand: 16 retired, 3 stalls (marked), 0 taken. 16 + 4 + 3 = 23.
# hand count: cycles=23 retired=16
# expect: a0=7 a1=8 a2=7 a3=9 a4=7 a5=7 a6=7 a7=14 s2=0 0x10004=7
    li   s0, 0x10000        # one instruction: the low part is 0
    li   t0, 7
    sw   t0, 0(s0)
    lw   a0, 0(s0)
    addi a1, a0, 1          # stall 1
    lw   a2, 0(s0)
    li   t1, 2
    add  a3, a2, t1         # one instruction in between: no stall
    lw   a4, 0(s0)
    sw   a4, 4(s0)          # stall 2: a store waits for its data too
    lw   a5, 4(s0)
    lw   a6, 0(s0)          # does not use a5: no stall
    add  a7, a5, a6         # stall 3, for a6
    lw   zero, 0(s0)
    add  s2, zero, zero     # x0 never waits: no stall
    ecall
