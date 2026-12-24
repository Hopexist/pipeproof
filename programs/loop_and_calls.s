# Sum of 1..10 in a loop, then doubled by a function reached with JAL and JALR.
# expect: a0=110 s1=110 t1=0 s2=0x20
    li   a0, 0
    li   t1, 10
loop:
    add  a0, a0, t1
    addi t1, t1, -1
    bne  t1, zero, loop
    jal  double
    li   t2, 0x29           # bit 0 of a JALR target is cleared: jumps to 0x28
    jalr s2, 0(t2)
    ecall                   # 0x20, never reached
    nop                     # 0x24
    beqz t1, done           # 0x28
double:
    add  s1, a0, a0
    ret
done:
    li   t1, 0
    add  a0, a0, a0
    ecall
