# A return address used as a data address, and a jump target loaded from memory.
# Instruction and data memory are separate, so these low addresses are free for data.
# expect: a0=17 a1=17 a2=17 a3=0
    li   s1, 17
    jal  t0, a
a:  sw   s1, 0(t0)          # return address, 1 instruction later
    jal  t1, b
b:  nop
    sw   s1, 4(t1)          # 2 later
    jal  t2, c
c:  nop
    nop
    sw   s1, 8(t2)          # 3 later
    jal  t0, d
d:  lw   a0, -36(t0)
    jal  t1, e
e:  nop
    lw   a1, -32(t1)
    jal  t2, f
f:  nop
    nop
    lw   a2, -28(t2)
    li   t3, 104            # the address of "end"
    sw   t3, 0(zero)
    lw   t4, 0(zero)
    nop
    nop
    jalr zero, 0(t4)        # loaded target, 3 later
    li   a3, 1              # must be skipped
end:
    ecall
