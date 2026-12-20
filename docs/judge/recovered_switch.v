// Transfer one command per rising edge. Reply is valid after that edge.
module recovered_switch(input wire clk, rst_n, symbol, output reg reply);
    reg [3:0] state;
    always @(posedge clk) begin
        if (!rst_n) begin state <= 0; reply <= 0; end
        else case ({state, symbol})
          5'd0: begin state <= 4'd0; reply <= 1'b0; end
          5'd1: begin state <= 4'd1; reply <= 1'b0; end
          5'd2: begin state <= 4'd2; reply <= 1'b0; end
          5'd3: begin state <= 4'd8; reply <= 1'b0; end
          5'd4: begin state <= 4'd8; reply <= 1'b0; end
          5'd5: begin state <= 4'd3; reply <= 1'b0; end
          5'd6: begin state <= 4'd8; reply <= 1'b0; end
          5'd7: begin state <= 4'd4; reply <= 1'b1; end
          5'd8: begin state <= 4'd6; reply <= 1'b1; end
          5'd9: begin state <= 4'd5; reply <= 1'b1; end
          5'd10: begin state <= 4'd9; reply <= 1'b1; end
          5'd11: begin state <= 4'd8; reply <= 1'b0; end
          5'd12: begin state <= 4'd4; reply <= 1'b0; end
          5'd13: begin state <= 4'd7; reply <= 1'b1; end
          5'd14: begin state <= 4'd4; reply <= 1'b1; end
          5'd15: begin state <= 4'd10; reply <= 1'b1; end
          5'd16: begin state <= 4'd8; reply <= 1'b0; end
          5'd17: begin state <= 4'd8; reply <= 1'b0; end
          5'd18: begin state <= 4'd8; reply <= 1'b0; end
          5'd19: begin state <= 4'd4; reply <= 1'b0; end
          5'd20: begin state <= 4'd11; reply <= 1'b1; end
          5'd21: begin state <= 4'd12; reply <= 1'b1; end
          5'd22: begin state <= 4'd10; reply <= 1'b1; end
          5'd23: begin state <= 4'd7; reply <= 1'b1; end
          5'd24: begin state <= 4'd13; reply <= 1'b1; end
          5'd25: begin state <= 4'd8; reply <= 1'b0; end
          5'd26: begin state <= 4'd8; reply <= 1'b0; end
          5'd27: begin state <= 4'd10; reply <= 1'b1; end
          default: begin state <= 0; reply <= 0; end
        endcase
    end
endmodule
