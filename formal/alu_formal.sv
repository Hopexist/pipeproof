// The ALU against a reference written from the RISC-V spec, for every operation and operand.
// Shifts and comparisons are built from single bits, so they share no operator with rtl/alu.sv.
module alu_formal (
    input logic        clk,
    input logic [3:0]  op,  // {funct7[5], funct3} of the OP instructions
    input logic [31:0] a,
    input logic [31:0] b
);
  logic [31:0] result;
  alu dut (.op(rv32_pkg::alu_op_e'(op)), .a, .b, .result);

  logic [31:0] sum, difference, left, right_zeros, right_sign;
  logic        carry, no_borrow, less_unsigned, less_signed;

  always_comb begin
    carry     = 1'b0;
    no_borrow = 1'b1;
    for (int i = 0; i < 32; i++) begin
      sum[i]        = a[i] ^ b[i] ^ carry;
      carry         = (a[i] && b[i]) || (carry && (a[i] || b[i]));
      difference[i] = a[i] ^ !b[i] ^ no_borrow;
      no_borrow     = (a[i] && !b[i]) || (no_borrow && (a[i] || !b[i]));
    end
    less_unsigned = !no_borrow;
    less_signed   = a[31] != b[31] ? a[31] : less_unsigned;
    for (int i = 0; i < 32; i++) begin
      left[i]        = i >= int'(b[4:0]) ? a[i - int'(b[4:0])] : 1'b0;
      right_zeros[i] = i + int'(b[4:0]) < 32 ? a[i + int'(b[4:0])] : 1'b0;
      right_sign[i]  = i + int'(b[4:0]) < 32 ? a[i + int'(b[4:0])] : a[31];
    end
  end

  always @(posedge clk) begin
    case (op)
      4'b0000: a_add:  assert (result == sum);
      4'b1000: a_sub:  assert (result == difference);
      4'b0001: a_sll:  assert (result == left);
      4'b0010: a_slt:  assert (result == 32'(less_signed));
      4'b0011: a_sltu: assert (result == 32'(less_unsigned));
      4'b0100: a_xor:  assert (result == ((a & ~b) | (~a & b)));
      4'b0101: a_srl:  assert (result == right_zeros);
      4'b1101: a_sra:  assert (result == right_sign);
      4'b0110: a_or:   assert (result == ~(~a & ~b));
      4'b0111: a_and:  assert (result == ~(~a | ~b));
      default: ;
    endcase
    // Each operation is reachable with a result that no simpler operation would give.
    c_add: cover (op == 4'b0000 && result < a);
    c_sub: cover (op == 4'b1000 && a < b);
    c_sll: cover (op == 4'b0001 && b[4:0] == 5'd31 && result != '0);
    c_slt: cover (op == 4'b0010 && less_signed && !less_unsigned);
    c_sltu: cover (op == 4'b0011 && less_unsigned && !less_signed);
    c_xor: cover (op == 4'b0100 && result != a && result != b && result != '0);
    c_srl: cover (op == 4'b0101 && a[31] && b[4:0] == 5'd31 && result == 32'd1);
    c_or: cover (op == 4'b0110 && result != a && result != b && result != '0);
    c_and: cover (op == 4'b0111 && result != a && result != b && result != '0);
    c_sra: cover (op == 4'b1101 && a[31] && b[4:0] == 5'd31 && result == '1);
  end
endmodule
