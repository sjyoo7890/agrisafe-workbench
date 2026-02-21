import React from "react";
import ReactDOM from "react-dom/client";
import { ConfigProvider } from "antd";
import koKR from "antd/locale/ko_KR";
import App from "./App";
import "./styles/index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ConfigProvider
      locale={koKR}
      theme={{
        token: {
          colorPrimary: "#1F4E79",
          colorSuccess: "#52C41A",
          colorWarning: "#FAAD14",
          colorError: "#FF4D4F",
          borderRadius: 6,
        },
        components: {
          Layout: { siderBg: "#fff" },
          Menu: { itemSelectedBg: "#E8F0FE", itemSelectedColor: "#1F4E79" },
        },
      }}
    >
      <App />
    </ConfigProvider>
  </React.StrictMode>,
);
