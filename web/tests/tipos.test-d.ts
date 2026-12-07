import { expectTypeOf, it } from "vitest";
import { CLAVES_ITEM_ANOTACION, type ItemAnotacion } from "../src/tipos/api";

it("ItemAnotacion tiene exactamente las claves permitidas (anotacion ciega)", () => {
  expectTypeOf<keyof ItemAnotacion>().toEqualTypeOf<(typeof CLAVES_ITEM_ANOTACION)[number]>();
});
