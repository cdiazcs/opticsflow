import fml from "./assets/fml.png?inline";
import demo from "./assets/demo.svg";

const demonstration = import.meta.env.MODE === "demo";
export const brand = {
  name: demonstration ? "OpticsFlow" : "FML Ópticas",
  branch: demonstration ? "Tienda demo" : "La Molina",
  logo: demonstration ? demo : fml,
  primary: "#4d56f2",
  mint: "#5ed5a7",
  demonstration,
  template: demonstration ? "v1" : "fml-original",
};
