import type { Meta, StoryObj } from "@storybook/react";
import FileUploader from "./FileUploader";

const meta: Meta<typeof FileUploader> = {
  title: "Common/FileUploader",
  component: FileUploader,
  tags: ["autodocs"],
};

export default meta;
type Story = StoryObj<typeof FileUploader>;

export const Default: Story = {
  args: {
    onUpload: async (file: File) => {
      console.log("Uploading:", file.name);
      await new Promise((r) => setTimeout(r, 1000));
    },
    accept: ".csv,.json,.parquet",
    maxSize: 100,
  },
};

export const ImageUpload: Story = {
  args: {
    onUpload: async (file: File) => console.log("Image:", file.name),
    accept: ".jpg,.jpeg,.png,.bmp",
    multiple: true,
    maxSize: 50,
  },
};
