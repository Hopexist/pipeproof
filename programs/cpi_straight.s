# No loads and no jumps, so every result is forwarded and nothing waits.
#
# Cycles run from the first fetch after reset (cycle 1) to the cycle in which ECALL retires.
# The first instruction retires in cycle 5; each later one adds 1, plus 1 per load-use stall
# and 2 per taken branch or jump. So: cycles = retired + 4 + stalls + 2 * taken.
#
# By hand: 10 retired, 0 stalls, 0 taken. 10 + 4 = 14.
# hand count: cycles=14 retired=10
# expect: a0=1 a1=2 a2=3 a3=1 a4=2 a5=16 a6=17 a7=16 s2=1
    li   a0, 1
    add  a1, a0, a0
    add  a2, a1, a0
    sub  a3, a2, a1
    xor  a4, a3, a2
    slli a5, a4, 3
    or   a6, a5, a0
    and  a7, a6, a5
    sltu s2, a0, a7
    ecall
