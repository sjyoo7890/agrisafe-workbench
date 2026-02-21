/* ── React Error Boundary ─────────────────────────────── */

import { Component, type ErrorInfo, type ReactNode } from "react";
import { Button, Result, Typography } from "antd";
import { BugOutlined } from "@ant-design/icons";

const { Paragraph, Text } = Typography;

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
  onError?: (error: Error, errorInfo: ErrorInfo) => void;
}

interface State {
  hasError: boolean;
  error: Error | null;
  errorInfo: ErrorInfo | null;
}

export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    this.setState({ errorInfo });
    this.props.onError?.(error, errorInfo);
    console.error("[ErrorBoundary]", error, errorInfo);
  }

  handleReset = (): void => {
    this.setState({ hasError: false, error: null, errorInfo: null });
  };

  handleReload = (): void => {
    window.location.reload();
  };

  render(): ReactNode {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback;

      return (
        <div className="flex items-center justify-center min-h-[400px] p-8">
          <Result
            status="error"
            title="오류가 발생했습니다"
            subTitle="예기치 않은 오류가 발생했습니다. 아래 버튼을 클릭하여 다시 시도해 주세요."
            icon={<BugOutlined style={{ color: "#FF4D4F" }} />}
            extra={[
              <Button type="primary" key="retry" onClick={this.handleReset}>
                다시 시도
              </Button>,
              <Button key="reload" onClick={this.handleReload}>
                페이지 새로고침
              </Button>,
            ]}
          >
            {process.env.NODE_ENV === "development" && this.state.error && (
              <div className="mt-4 text-left">
                <Paragraph>
                  <Text strong className="text-red-500">
                    {this.state.error.toString()}
                  </Text>
                </Paragraph>
                {this.state.errorInfo && (
                  <Paragraph>
                    <pre className="text-xs bg-gray-100 p-3 rounded overflow-auto max-h-48">
                      {this.state.errorInfo.componentStack}
                    </pre>
                  </Paragraph>
                )}
              </div>
            )}
          </Result>
        </div>
      );
    }

    return this.props.children;
  }
}
