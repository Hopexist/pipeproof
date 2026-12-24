module branch_unit
  import rv32_pkg::*;
(
    input  logic        is_branch,
    input  logic        is_jal,
    input  logic        is_jalr,
    input  branch_op_e  op,
    input  logic [31:0] rs1,
    input  logic [31:0] rs2,
    input  logic [31:0] pc,
    input  logic [31:0] imm,
    output logic        redirect,
    output logic [31:0] target,
    output logic        misaligned
);
  logic        condition;
  logic [31:0] sum;

  always_comb begin
    unique case (op)
      BR_EQ:   condition = rs1 == rs2;
      BR_NE:   condition = rs1 != rs2;
      BR_LT:   condition = $signed(rs1) < $signed(rs2);
      BR_GE:   condition = $signed(rs1) >= $signed(rs2);
      BR_LTU:  condition = rs1 < rs2;
      BR_GEU:  condition = rs1 >= rs2;
      default: condition = 1'b0;
    endcase
  end

  assign sum        = (is_jalr ? rs1 : pc) + imm;
  assign redirect   = is_jal || is_jalr || (is_branch && condition);
  assign target     = {sum[31:1], sum[0] && !is_jalr};
  assign misaligned = redirect && target[1:0] != 2'b00;
endmodule
