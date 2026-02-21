/* ── Zustand 전역 상태 관리 ─────────────────────────────── */

import { create } from "zustand";
import type { User, TrainingProgress } from "../types";

// ── Auth Store ──
interface AuthState {
  user: User | null;
  token: string | null;
  setAuth: (user: User, token: string) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: localStorage.getItem("token"),
  setAuth: (user, token) => {
    localStorage.setItem("token", token);
    set({ user, token });
  },
  logout: () => {
    localStorage.removeItem("token");
    set({ user: null, token: null });
  },
}));

// ── Training Monitor Store ──
interface TrainingState {
  activeJobs: Record<string, TrainingProgress>;
  updateJob: (jobId: string, progress: TrainingProgress) => void;
  removeJob: (jobId: string) => void;
}

export const useTrainingStore = create<TrainingState>((set) => ({
  activeJobs: {},
  updateJob: (jobId, progress) =>
    set((state) => ({
      activeJobs: { ...state.activeJobs, [jobId]: progress },
    })),
  removeJob: (jobId) =>
    set((state) => {
      const jobs = { ...state.activeJobs };
      delete jobs[jobId];
      return { activeJobs: jobs };
    }),
}));

// ── UI Store ──
interface UIState {
  sidebarCollapsed: boolean;
  darkMode: boolean;
  toggleSidebar: () => void;
  toggleDarkMode: () => void;
}

export const useUIStore = create<UIState>((set) => ({
  sidebarCollapsed: false,
  darkMode: false,
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  toggleDarkMode: () => set((s) => ({ darkMode: !s.darkMode })),
}));
