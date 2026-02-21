import { BrowserRouter } from "react-router-dom";
import MainLayout from "./layouts/MainLayout";
import AppRoutes from "./routes";
import ErrorBoundary from "./components/common/ErrorBoundary";
import { setupGlobalErrorHandler } from "./utils/errorHandler";

// 전역 에러 핸들러 등록
setupGlobalErrorHandler();

export default function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <MainLayout>
          <ErrorBoundary>
            <AppRoutes />
          </ErrorBoundary>
        </MainLayout>
      </BrowserRouter>
    </ErrorBoundary>
  );
}
