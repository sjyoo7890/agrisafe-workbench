import type { Preview } from "@storybook/react";
import { ConfigProvider } from "antd";
import koKR from "antd/locale/ko_KR";
import "../src/styles/index.css";

const preview: Preview = {
  parameters: {
    controls: {
      matchers: {
        color: /(background|color)$/i,
        date: /Date$/i,
      },
    },
    layout: "centered",
  },
  decorators: [
    (Story) => (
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
        }}
      >
        <div style={{ padding: 24 }}>
          <Story />
        </div>
      </ConfigProvider>
    ),
  ],
};

export default preview;
