module decoder
  import rv32_pkg::*;
(
    input  logic [31:0] insn,
    // Register addresses are 0 when the instruction does not use them.
    output logic [4:0]  rd_addr,
    output logic [4:0]  rs1_addr,
    output logic [4:0]  rs2_addr,
    output imm_type_e   imm_type,
    output alu_op_e     alu_op,
    output alu_a_sel_e  alu_a_sel,
    output logic        alu_b_imm,
    output logic        is_load,
    output logic        is_store,
    output logic        is_branch,
    output logic        is_jal,
    output logic        is_jalr,
    output logic        is_env,      // ECALL or EBREAK
    output logic        illegal
);
  /* verilator lint_off UNUSED */
  // Stub: replaced once the test has been seen failing.
  assign rd_addr = '0;
  assign rs1_addr = '0;
  assign rs2_addr = '0;
  assign imm_type = imm_type_e'(0);
  assign alu_op = alu_op_e'(0);
  assign alu_a_sel = alu_a_sel_e'(0);
  assign alu_b_imm = '0;
  assign is_load = '0;
  assign is_store = '0;
  assign is_branch = '0;
  assign is_jal = '0;
  assign is_jalr = '0;
  assign is_env = '0;
  assign illegal = '0;
endmodule
