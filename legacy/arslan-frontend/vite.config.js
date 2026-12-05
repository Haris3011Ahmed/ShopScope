import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
var srcDir = new URL("./src", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
export default defineConfig({
    plugins: [react()],
    resolve: {
        alias: { "@": srcDir },
    },
});
