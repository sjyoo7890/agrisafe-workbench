/* ── 메인 레이아웃: Sider + Header + Content ────────── */

import { useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { Layout, Menu, Typography, Button, Avatar, Dropdown, theme } from "antd";
import {
  DashboardOutlined,
  DatabaseOutlined,
  ExperimentOutlined,
  RocketOutlined,
  BarChartOutlined,
  CloudServerOutlined,
  AppstoreOutlined,
  ThunderboltOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  UserOutlined,
  LogoutOutlined,
  BulbOutlined,
} from "@ant-design/icons";
import type { MenuProps } from "antd";
import { useUIStore, useAuthStore } from "../store";

const { Header, Sider, Content } = Layout;

const menuItems: MenuProps["items"] = [
  {
    key: "/",
    icon: <DashboardOutlined />,
    label: "대시보드",
  },
  {
    key: "/data",
    icon: <DatabaseOutlined />,
    label: "데이터 관리",
  },
  {
    key: "/models",
    icon: <AppstoreOutlined />,
    label: "모델 스튜디오",
  },
  {
    key: "training-group",
    icon: <ThunderboltOutlined />,
    label: "학습",
    children: [
      { key: "/training", label: "학습 실행" },
      { key: "/training/history", label: "학습 이력" },
    ],
  },
  {
    key: "/experiments",
    icon: <ExperimentOutlined />,
    label: "실험 관리",
  },
  {
    key: "inference-group",
    icon: <RocketOutlined />,
    label: "추론",
    children: [
      { key: "/inference", label: "추론 테스트" },
      { key: "/inference/batch", label: "배치 추론" },
    ],
  },
  {
    key: "/deployments",
    icon: <CloudServerOutlined />,
    label: "배포 관리",
  },
  {
    key: "/registry",
    icon: <BarChartOutlined />,
    label: "모델 레지스트리",
  },
];

export default function MainLayout({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate();
  const location = useLocation();
  const collapsed = useUIStore((s) => s.sidebarCollapsed);
  const toggleSidebar = useUIStore((s) => s.toggleSidebar);
  const logout = useAuthStore((s) => s.logout);
  const { token: themeToken } = theme.useToken();

  // 현재 경로에 맞는 선택된 키
  const selectedKey = "/" + (location.pathname.split("/")[1] || "");

  const userMenu: MenuProps["items"] = [
    { key: "logout", icon: <LogoutOutlined />, label: "로그아웃", onClick: logout },
  ];

  return (
    <Layout className="min-h-screen">
      <Sider
        trigger={null}
        collapsible
        collapsed={collapsed}
        width={240}
        className="!fixed left-0 top-0 bottom-0 z-10 overflow-auto"
        style={{ background: themeToken.colorBgContainer }}
      >
        {/* 로고 */}
        <div className="h-16 flex items-center justify-center border-b border-gray-200">
          <BulbOutlined style={{ fontSize: 24, color: "#1F4E79" }} />
          {!collapsed && (
            <Typography.Title level={5} className="!mb-0 !ml-2" style={{ color: "#1F4E79" }}>
              AgriSafe
            </Typography.Title>
          )}
        </div>

        {/* 사이드 메뉴 */}
        <Menu
          mode="inline"
          selectedKeys={[selectedKey]}
          defaultOpenKeys={["training-group", "inference-group"]}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
          className="border-r-0"
        />
      </Sider>

      <Layout style={{ marginLeft: collapsed ? 80 : 240, transition: "margin-left 0.2s" }}>
        {/* 헤더 */}
        <Header
          className="flex items-center justify-between px-4"
          style={{ background: themeToken.colorBgContainer, padding: "0 24px", borderBottom: "1px solid #f0f0f0" }}
        >
          <Button
            type="text"
            icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
            onClick={toggleSidebar}
          />
          <div className="flex items-center gap-3">
            <Dropdown menu={{ items: userMenu }} placement="bottomRight">
              <Avatar icon={<UserOutlined />} style={{ backgroundColor: "#1F4E79", cursor: "pointer" }} />
            </Dropdown>
          </div>
        </Header>

        {/* 콘텐츠 */}
        <Content className="m-4 p-6 bg-white rounded-lg min-h-[calc(100vh-128px)]">
          {children}
        </Content>
      </Layout>
    </Layout>
  );
}
