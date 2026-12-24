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
  localparam logic [31:0] INSN_ECALL  = 32'h0000_0073;
  localparam logic [31:0] INSN_EBREAK = 32'h0010_0073;
  localparam logic [6:0]  F7_BASE     = 7'b0000000;
  localparam logic [6:0]  F7_ALT      = 7'b0100000;
  localparam logic [2:0]  F3_ADD_SUB  = 3'b000;
  localparam logic [2:0]  F3_SLL      = 3'b001;
  localparam logic [2:0]  F3_SRL_SRA  = 3'b101;

  logic [2:0] funct3;
  logic [6:0] funct7;
  logic       has_rd, has_rs1, has_rs2, legal;

  assign funct3 = insn[14:12];
  assign funct7 = insn[31:25];

  always_comb begin
    {has_rd, has_rs1, has_rs2} = 3'b000;
    legal     = 1'b0;
    imm_type  = IMM_I;
    alu_op    = ALU_ADD;
    alu_a_sel = A_RS1;
    alu_b_imm = 1'b1;

    unique case (insn[6:0])
      OPC_LUI: begin
        legal     = 1'b1;
        has_rd    = 1'b1;
        imm_type  = IMM_U;
        alu_a_sel = A_ZERO;
      end
      OPC_AUIPC: begin
        legal     = 1'b1;
        has_rd    = 1'b1;
        imm_type  = IMM_U;
        alu_a_sel = A_PC;
      end
      OPC_JAL: begin
        legal    = 1'b1;
        has_rd   = 1'b1;
        imm_type = IMM_J;
      end
      OPC_JALR: begin
        legal             = funct3 == 3'b000;
        {has_rd, has_rs1} = 2'b11;
      end
      OPC_BRANCH: begin
        legal              = funct3 inside {BR_EQ, BR_NE, BR_LT, BR_GE, BR_LTU, BR_GEU};
        {has_rs1, has_rs2} = 2'b11;
        imm_type           = IMM_B;
      end
      OPC_LOAD: begin
        legal             = funct3 inside {MEM_B, MEM_H, MEM_W, MEM_BU, MEM_HU};
        {has_rd, has_rs1} = 2'b11;
      end
      OPC_STORE: begin
        legal              = funct3 inside {MEM_B, MEM_H, MEM_W};
        {has_rs1, has_rs2} = 2'b11;
        imm_type           = IMM_S;
      end
      OPC_OP_IMM: begin
        unique case (funct3)
          F3_SLL:     legal = funct7 == F7_BASE;
          F3_SRL_SRA: legal = funct7 inside {F7_BASE, F7_ALT};
          default:    legal = 1'b1;
        endcase
        {has_rd, has_rs1} = 2'b11;
        // Bit 30 selects SRAI; in the other operations it belongs to the immediate.
        alu_op = alu_op_e'({funct3 == F3_SRL_SRA && funct7[5], funct3});
      end
      OPC_OP: begin
        legal = funct7 == F7_BASE || (funct7 == F7_ALT && funct3 inside {F3_ADD_SUB, F3_SRL_SRA});
        {has_rd, has_rs1, has_rs2} = 3'b111;
        alu_b_imm = 1'b0;
        alu_op    = alu_op_e'({funct7[5], funct3});
      end
      OPC_FENCE:  legal = funct3 == 3'b000;
      OPC_SYSTEM: legal = insn inside {INSN_ECALL, INSN_EBREAK};
      default:    legal = 1'b0;
    endcase
  end

  assign illegal   = !legal;
  assign rd_addr   = {5{legal && has_rd}} & insn[11:7];
  assign rs1_addr  = {5{legal && has_rs1}} & insn[19:15];
  assign rs2_addr  = {5{legal && has_rs2}} & insn[24:20];
  assign is_load   = legal && insn[6:0] == OPC_LOAD;
  assign is_store  = legal && insn[6:0] == OPC_STORE;
  assign is_branch = legal && insn[6:0] == OPC_BRANCH;
  assign is_jal    = legal && insn[6:0] == OPC_JAL;
  assign is_jalr   = legal && insn[6:0] == OPC_JALR;
  assign is_env    = legal && insn[6:0] == OPC_SYSTEM;
endmodule
