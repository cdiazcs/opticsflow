import { createRoot } from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router-dom";
import { App } from "./App";
import "@fontsource-variable/inter/index.css";
import "./styles.css";
import { brand } from "./brand";
document.documentElement.style.setProperty("--brand", brand.primary);
document.documentElement.style.setProperty("--mint", brand.mint);
const favicon = document.createElement("link");
favicon.rel = "icon";
favicon.href = brand.logo;
document.head.append(favicon);

const client = new QueryClient({
  defaultOptions: { queries: { staleTime: 15000 } },
});
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </QueryClientProvider>,
);
