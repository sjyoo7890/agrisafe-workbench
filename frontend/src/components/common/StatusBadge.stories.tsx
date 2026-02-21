import type { Meta, StoryObj } from "@storybook/react";
import StatusBadge from "./StatusBadge";

const meta: Meta<typeof StatusBadge> = {
  title: "Common/StatusBadge",
  component: StatusBadge,
  tags: ["autodocs"],
  argTypes: {
    status: {
      control: "select",
      options: [
        "created", "ready", "completed", "running", "failed",
        "error", "stopped", "queued", "pending", "draft",
        "staging", "production", "archived",
      ],
    },
    size: {
      control: "select",
      options: ["small", "default"],
    },
  },
};

export default meta;
type Story = StoryObj<typeof StatusBadge>;

export const Completed: Story = { args: { status: "completed" } };
export const Running: Story = { args: { status: "running" } };
export const Failed: Story = { args: { status: "failed" } };
export const Pending: Story = { args: { status: "pending" } };
export const Draft: Story = { args: { status: "draft" } };
export const Staging: Story = { args: { status: "staging" } };
export const Production: Story = { args: { status: "production" } };
export const Small: Story = { args: { status: "running", size: "small" } };

export const AllStatuses: Story = {
  render: () => (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
      {[
        "created", "ready", "completed", "running", "failed",
        "error", "stopped", "queued", "pending", "draft",
        "staging", "production", "archived", "uploading",
        "validating", "processing",
      ].map((s) => (
        <StatusBadge key={s} status={s} />
      ))}
    </div>
  ),
};
