import "@fontsource/dela-gothic-one/latin-400.css";
import { createRoot } from "react-dom/client";

import App from "./App";
import "./index.css";
import { prepareWindow } from "./services/telegram";

prepareWindow();
createRoot(document.getElementById("root")!).render(<App />);
