import { it, expect } from "vitest";
import { estimate } from "./economics";
it("distingue el costo cero del desconocido y protege el denominador", () => {
  expect(estimate("250", "100", "10").margin).toBe("60.00 %");
  expect(estimate("250", "", "10").investment).toBe("—");
  expect(estimate("250", "0", "10").margin).toBe("100.00 %");
  expect(estimate("0", "1", "10").margin).toBe("—");
  expect(estimate("0.30", "0,10", "3").profit).toBe("S/ 0.20");
});
