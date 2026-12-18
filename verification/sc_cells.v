module sg13cmos5l_buf_8(input A,output X); assign X=A; endmodule
module sg13cmos5l_buf_1(input A,output X); assign X=A; endmodule
module sg13cmos5l_mux2_1(input A0,A1,S,output X); assign X=S ? A1 : A0; endmodule
