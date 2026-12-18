library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.widths.all;

entity counter is
  port (
    clk, reset : in std_logic;
    count : out std_logic_vector(bits - 1 downto 0)
  );
end entity;

architecture rtl of counter is
  signal value : unsigned(count'range);
begin
  process (clk)
  begin
    if rising_edge(clk) then
      if reset = '1' then
        value <= (others => '0');
      else
        value <= value + 1;
      end if;
    end if;
  end process;
  count <= std_logic_vector(value);
end architecture;
