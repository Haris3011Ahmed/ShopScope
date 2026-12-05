import React from "react";
import ReactDOM from "react-dom/client";
import { Providers } from "./app/providers";
import { AppRouter } from "./app/router";
import "./styles/tokens.css";
import "./styles/canvas.css";
import "./styles/components.css";
import "./styles/shell.css";
import "./styles/appearance-page.css";
import "./styles/auth.css";
import "./styles/features.css";
import "./styles/analytics.css";
import "./styles/success-burst.css";
import "./styles/page-curtain.css";
import "./styles/catalog.css";
import "./styles/purchases.css";
import "./styles/expenses-staff.css";
import "./styles/pos-fix.css";
import "./styles/ai.css";
import "./styles/ai-chat.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <Providers>
      <AppRouter />
    </Providers>
  </React.StrictMode>
);
