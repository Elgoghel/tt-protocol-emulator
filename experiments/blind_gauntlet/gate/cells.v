// Functional view of the cells used, written by Yosys 0.33 from
// sg13cmos5l_stdcell_typ_1p20V_25C.lib, IHP-Open-PDK e73adb4045731ddec21634146d536380057f6a26.
module sg13cmos5l_a21o_1(X, A1, A2, B1);
  wire _0_;
  wire _1_;
  input A1;
  wire A1;
  input A2;
  wire A2;
  input B1;
  wire B1;
  output X;
  wire X;
  assign _0_ = A1 & A2;
  assign _1_ = _0_ | B1;
  assign X = _1_;
endmodule

module sg13cmos5l_a21oi_1(Y, A1, A2, B1);
  wire _0_;
  wire _1_;
  wire _2_;
  input A1;
  wire A1;
  input A2;
  wire A2;
  input B1;
  wire B1;
  output Y;
  wire Y;
  assign _0_ = ~_2_;
  assign _1_ = A1 & A2;
  assign _2_ = _1_ | B1;
  assign Y = _0_;
endmodule

module sg13cmos5l_a21oi_2(Y, A1, A2, B1);
  wire _0_;
  wire _1_;
  wire _2_;
  input A1;
  wire A1;
  input A2;
  wire A2;
  input B1;
  wire B1;
  output Y;
  wire Y;
  assign _0_ = ~_2_;
  assign _1_ = A1 & A2;
  assign _2_ = _1_ | B1;
  assign Y = _0_;
endmodule

module sg13cmos5l_a221oi_1(Y, A1, A2, B1, B2, C1);
  wire _0_;
  wire _1_;
  wire _2_;
  wire _3_;
  wire _4_;
  input A1;
  wire A1;
  input A2;
  wire A2;
  input B1;
  wire B1;
  input B2;
  wire B2;
  input C1;
  wire C1;
  output Y;
  wire Y;
  assign _0_ = ~_4_;
  assign _1_ = A1 & A2;
  assign _2_ = B1 & B2;
  assign _3_ = _1_ | _2_;
  assign _4_ = _3_ | C1;
  assign Y = _0_;
endmodule

module sg13cmos5l_a22oi_1(Y, A1, A2, B1, B2);
  wire _0_;
  wire _1_;
  wire _2_;
  wire _3_;
  input A1;
  wire A1;
  input A2;
  wire A2;
  input B1;
  wire B1;
  input B2;
  wire B2;
  output Y;
  wire Y;
  assign _0_ = ~_3_;
  assign _1_ = A1 & A2;
  assign _2_ = B1 & B2;
  assign _3_ = _1_ | _2_;
  assign Y = _0_;
endmodule

module sg13cmos5l_and2_1(A, B, X);
  wire _0_;
  input A;
  wire A;
  input B;
  wire B;
  output X;
  wire X;
  assign _0_ = A & B;
  assign X = _0_;
endmodule

module sg13cmos5l_and3_1(A, B, C, X);
  wire _0_;
  wire _1_;
  input A;
  wire A;
  input B;
  wire B;
  input C;
  wire C;
  output X;
  wire X;
  assign _0_ = A & B;
  assign _1_ = _0_ & C;
  assign X = _1_;
endmodule

module sg13cmos5l_and4_1(A, B, C, D, X);
  wire _0_;
  wire _1_;
  wire _2_;
  input A;
  wire A;
  input B;
  wire B;
  input C;
  wire C;
  input D;
  wire D;
  output X;
  wire X;
  assign _0_ = A & B;
  assign _1_ = _0_ & C;
  assign _2_ = _1_ & D;
  assign X = _2_;
endmodule

module sg13cmos5l_antennanp(A);
  input A;
  wire A;
endmodule

module sg13cmos5l_buf_1(A, X);
  input A;
  wire A;
  output X;
  wire X;
  assign X = A;
endmodule

module sg13cmos5l_buf_16(A, X);
  input A;
  wire A;
  output X;
  wire X;
  assign X = A;
endmodule

module sg13cmos5l_buf_2(A, X);
  input A;
  wire A;
  output X;
  wire X;
  assign X = A;
endmodule

module sg13cmos5l_buf_4(A, X);
  input A;
  wire A;
  output X;
  wire X;
  assign X = A;
endmodule

module sg13cmos5l_buf_8(A, X);
  input A;
  wire A;
  output X;
  wire X;
  assign X = A;
endmodule

module sg13cmos5l_decap_4();
endmodule

module sg13cmos5l_decap_8();
endmodule

module sg13cmos5l_dfrbpq_1(CLK, D, Q, RESET_B);
  wire _0_;
  input CLK;
  wire CLK;
  input D;
  wire D;
  reg IQ;
  wire IQN;
  output Q;
  wire Q;
  input RESET_B;
  wire RESET_B;
  assign IQN = ~IQ;
  always @(posedge CLK, negedge RESET_B)
    if (!RESET_B) IQ <= 1'h0;
    else IQ <= D;
  assign _0_ = ~RESET_B;
  assign Q = IQ;
endmodule

module sg13cmos5l_dlygate4sd3_1(A, X);
  input A;
  wire A;
  output X;
  wire X;
  assign X = A;
endmodule

module sg13cmos5l_fill_1();
endmodule

module sg13cmos5l_fill_2();
endmodule

module sg13cmos5l_inv_1(A, Y);
  wire _0_;
  input A;
  wire A;
  output Y;
  wire Y;
  assign _0_ = ~A;
  assign Y = _0_;
endmodule

module sg13cmos5l_inv_2(A, Y);
  wire _0_;
  input A;
  wire A;
  output Y;
  wire Y;
  assign _0_ = ~A;
  assign Y = _0_;
endmodule

module sg13cmos5l_mux2_1(S, X, A1, A0);
  wire _0_;
  wire _1_;
  wire _2_;
  wire _3_;
  input A0;
  wire A0;
  input A1;
  wire A1;
  input S;
  wire S;
  output X;
  wire X;
  assign _0_ = ~S;
  assign _1_ = _0_ & A0;
  assign _2_ = S & A1;
  assign _3_ = _1_ | _2_;
  assign X = _3_;
endmodule

module sg13cmos5l_mux4_1(X, A1, A2, A0, A3, S0, S1);
  wire _00_;
  wire _01_;
  wire _02_;
  wire _03_;
  wire _04_;
  wire _05_;
  wire _06_;
  wire _07_;
  wire _08_;
  wire _09_;
  wire _10_;
  wire _11_;
  wire _12_;
  wire _13_;
  wire _14_;
  input A0;
  wire A0;
  input A1;
  wire A1;
  input A2;
  wire A2;
  input A3;
  wire A3;
  input S0;
  wire S0;
  input S1;
  wire S1;
  output X;
  wire X;
  assign _00_ = ~S0;
  assign _01_ = ~S1;
  assign _02_ = ~S1;
  assign _03_ = ~S0;
  assign _04_ = _00_ & _01_;
  assign _05_ = A0 & _04_;
  assign _06_ = S0 & _02_;
  assign _07_ = A1 & _06_;
  assign _08_ = _03_ & S1;
  assign _09_ = A2 & _08_;
  assign _10_ = S0 & S1;
  assign _11_ = A3 & _10_;
  assign _12_ = _05_ | _07_;
  assign _13_ = _12_ | _09_;
  assign _14_ = _13_ | _11_;
  assign X = _14_;
endmodule

module sg13cmos5l_nand2_1(A, B, Y);
  wire _0_;
  wire _1_;
  input A;
  wire A;
  input B;
  wire B;
  output Y;
  wire Y;
  assign _0_ = ~_1_;
  assign _1_ = A & B;
  assign Y = _0_;
endmodule

module sg13cmos5l_nand2_2(A, B, Y);
  wire _0_;
  wire _1_;
  input A;
  wire A;
  input B;
  wire B;
  output Y;
  wire Y;
  assign _0_ = ~_1_;
  assign _1_ = A & B;
  assign Y = _0_;
endmodule

module sg13cmos5l_nand2b_1(B, Y, A_N);
  wire _0_;
  wire _1_;
  wire _2_;
  input A_N;
  wire A_N;
  input B;
  wire B;
  output Y;
  wire Y;
  assign _0_ = ~A_N;
  assign _1_ = ~_2_;
  assign _2_ = _0_ & B;
  assign Y = _1_;
endmodule

module sg13cmos5l_nand3_1(A, B, C, Y);
  wire _0_;
  wire _1_;
  wire _2_;
  input A;
  wire A;
  input B;
  wire B;
  input C;
  wire C;
  output Y;
  wire Y;
  assign _0_ = ~_2_;
  assign _1_ = A & B;
  assign _2_ = _1_ & C;
  assign Y = _0_;
endmodule

module sg13cmos5l_nand3b_1(B, C, Y, A_N);
  wire _0_;
  wire _1_;
  wire _2_;
  wire _3_;
  input A_N;
  wire A_N;
  input B;
  wire B;
  input C;
  wire C;
  output Y;
  wire Y;
  assign _0_ = ~A_N;
  assign _1_ = ~_3_;
  assign _2_ = _0_ & B;
  assign _3_ = _2_ & C;
  assign Y = _1_;
endmodule

module sg13cmos5l_nand4_1(A, B, C, D, Y);
  wire _0_;
  wire _1_;
  wire _2_;
  wire _3_;
  input A;
  wire A;
  input B;
  wire B;
  input C;
  wire C;
  input D;
  wire D;
  output Y;
  wire Y;
  assign _0_ = ~_3_;
  assign _1_ = A & B;
  assign _2_ = _1_ & C;
  assign _3_ = _2_ & D;
  assign Y = _0_;
endmodule

module sg13cmos5l_nor2_1(A, B, Y);
  wire _0_;
  wire _1_;
  input A;
  wire A;
  input B;
  wire B;
  output Y;
  wire Y;
  assign _0_ = ~_1_;
  assign _1_ = A | B;
  assign Y = _0_;
endmodule

module sg13cmos5l_nor2_2(A, B, Y);
  wire _0_;
  wire _1_;
  input A;
  wire A;
  input B;
  wire B;
  output Y;
  wire Y;
  assign _0_ = ~_1_;
  assign _1_ = A | B;
  assign Y = _0_;
endmodule

module sg13cmos5l_nor2b_1(A, Y, B_N);
  wire _0_;
  wire _1_;
  wire _2_;
  input A;
  wire A;
  input B_N;
  wire B_N;
  output Y;
  wire Y;
  assign _0_ = ~B_N;
  assign _1_ = ~_2_;
  assign _2_ = A | _0_;
  assign Y = _1_;
endmodule

module sg13cmos5l_nor3_1(A, B, C, Y);
  wire _0_;
  wire _1_;
  wire _2_;
  input A;
  wire A;
  input B;
  wire B;
  input C;
  wire C;
  output Y;
  wire Y;
  assign _0_ = ~_2_;
  assign _1_ = A | B;
  assign _2_ = _1_ | C;
  assign Y = _0_;
endmodule

module sg13cmos5l_nor3_2(A, B, C, Y);
  wire _0_;
  wire _1_;
  wire _2_;
  input A;
  wire A;
  input B;
  wire B;
  input C;
  wire C;
  output Y;
  wire Y;
  assign _0_ = ~_2_;
  assign _1_ = A | B;
  assign _2_ = _1_ | C;
  assign Y = _0_;
endmodule

module sg13cmos5l_nor4_1(A, B, C, D, Y);
  wire _0_;
  wire _1_;
  wire _2_;
  wire _3_;
  input A;
  wire A;
  input B;
  wire B;
  input C;
  wire C;
  input D;
  wire D;
  output Y;
  wire Y;
  assign _0_ = ~_3_;
  assign _1_ = A | B;
  assign _2_ = _1_ | C;
  assign _3_ = _2_ | D;
  assign Y = _0_;
endmodule

module sg13cmos5l_nor4_2(A, B, C, D, Y);
  wire _0_;
  wire _1_;
  wire _2_;
  wire _3_;
  input A;
  wire A;
  input B;
  wire B;
  input C;
  wire C;
  input D;
  wire D;
  output Y;
  wire Y;
  assign _0_ = ~_3_;
  assign _1_ = A | B;
  assign _2_ = _1_ | C;
  assign _3_ = _2_ | D;
  assign Y = _0_;
endmodule

module sg13cmos5l_o21ai_1(Y, A1, A2, B1);
  wire _0_;
  wire _1_;
  wire _2_;
  input A1;
  wire A1;
  input A2;
  wire A2;
  input B1;
  wire B1;
  output Y;
  wire Y;
  assign _0_ = ~_1_;
  assign _1_ = _2_ & B1;
  assign _2_ = A1 | A2;
  assign Y = _0_;
endmodule

module sg13cmos5l_or2_1(A, B, X);
  wire _0_;
  input A;
  wire A;
  input B;
  wire B;
  output X;
  wire X;
  assign _0_ = A | B;
  assign X = _0_;
endmodule

module sg13cmos5l_or3_1(A, B, C, X);
  wire _0_;
  wire _1_;
  input A;
  wire A;
  input B;
  wire B;
  input C;
  wire C;
  output X;
  wire X;
  assign _0_ = A | B;
  assign _1_ = _0_ | C;
  assign X = _1_;
endmodule

module sg13cmos5l_or4_1(A, B, C, D, X);
  wire _0_;
  wire _1_;
  wire _2_;
  input A;
  wire A;
  input B;
  wire B;
  input C;
  wire C;
  input D;
  wire D;
  output X;
  wire X;
  assign _0_ = A | B;
  assign _1_ = _0_ | C;
  assign _2_ = _1_ | D;
  assign X = _2_;
endmodule

module sg13cmos5l_tiehi(L_HI);
  output L_HI;
  wire L_HI;
  assign L_HI = 1'h1;
endmodule

module sg13cmos5l_tielo(L_LO);
  output L_LO;
  wire L_LO;
  assign L_LO = 1'h0;
endmodule

module sg13cmos5l_xnor2_1(A, B, Y);
  wire _0_;
  wire _1_;
  input A;
  wire A;
  input B;
  wire B;
  output Y;
  wire Y;
  assign _0_ = ~_1_;
  assign _1_ = A ^ B;
  assign Y = _0_;
endmodule

module sg13cmos5l_xor2_1(A, B, X);
  wire _0_;
  input A;
  wire A;
  input B;
  wire B;
  output X;
  wire X;
  assign _0_ = A ^ B;
  assign X = _0_;
endmodule
