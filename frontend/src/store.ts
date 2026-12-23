import { create } from "zustand";

type ViewState = {
  selectedDroneId: string | null;
  cameraMode: "orbit" | "follow" | "top" | "overview";
  quality: "low" | "balanced" | "high";
  showFlood: boolean;
  showRoutes: boolean;
  showRestricted: boolean;
  setSelectedDrone: (droneId: string | null) => void;
  setCameraMode: (mode: "orbit" | "follow" | "top" | "overview") => void;
  setQuality: (quality: "low" | "balanced" | "high") => void;
  toggleFlood: () => void;
  toggleRoutes: () => void;
  toggleRestricted: () => void;
};

export const useViewStore = create<ViewState>((set) => ({
  selectedDroneId: null,
  cameraMode: "overview",
  quality: "balanced",
  showFlood: true,
  showRoutes: true,
  showRestricted: true,
  setSelectedDrone: (droneId) => set({ selectedDroneId: droneId }),
  setCameraMode: (cameraMode) => set({ cameraMode }),
  setQuality: (quality) => set({ quality }),
  toggleFlood: () => set((state) => ({ showFlood: !state.showFlood })),
  toggleRoutes: () => set((state) => ({ showRoutes: !state.showRoutes })),
  toggleRestricted: () =>
    set((state) => ({ showRestricted: !state.showRestricted })),
}));
