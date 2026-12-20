// Transfer one command per rising edge. Reply is valid after that edge.
module recovered_blind4(input wire clk, rst_n, symbol, output reg reply);
    reg [2:0] state;
    always @(posedge clk) begin
        if (!rst_n) begin state <= 0; reply <= 0; end
        else case ({state, symbol})
          4'd0: begin state <= 3'd1; reply <= 1'b0; end
          4'd1: begin state <= 3'd0; reply <= 1'b1; end
          4'd2: begin state <= 3'd2; reply <= 1'b0; end
          4'd3: begin state <= 3'd6; reply <= 1'b0; end
          4'd4: begin state <= 3'd6; reply <= 1'b0; end
          4'd5: begin state <= 3'd3; reply <= 1'b0; end
          4'd6: begin state <= 3'd4; reply <= 1'b0; end
          4'd7: begin state <= 3'd2; reply <= 1'b0; end
          4'd8: begin state <= 3'd5; reply <= 1'b0; end
          4'd9: begin state <= 3'd4; reply <= 1'b1; end
          4'd10: begin state <= 3'd0; reply <= 1'b1; end
          4'd11: begin state <= 3'd2; reply <= 1'b1; end
          4'd12: begin state <= 3'd7; reply <= 1'b0; end
          4'd13: begin state <= 3'd2; reply <= 1'b1; end
          4'd14: begin state <= 3'd3; reply <= 1'b0; end
          4'd15: begin state <= 3'd4; reply <= 1'b0; end
          default: begin state <= 0; reply <= 0; end
        endcase
    end
endmodule
