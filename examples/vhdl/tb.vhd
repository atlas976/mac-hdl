library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity tb is
end entity;

architecture test of tb is
  signal clk : std_logic := '0';
  signal reset : std_logic := '1';
  signal count : std_logic_vector(3 downto 0);
begin
  dut : entity work.counter port map (clk, reset, count);
  clk <= not clk after 5 ns;
  process
  begin
    for i in 0 to 20 loop
      wait until falling_edge(clk);
      assert unsigned(count) = i mod 16 report "counter mismatch" severity failure;
      reset <= '0';
    end loop;
    std.env.finish;
  end process;
end architecture;
