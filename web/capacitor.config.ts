import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "dev.jarv.opentick",
  appName: "OpenTick",
  webDir: "dist",
  android: {
    allowMixedContent: false,
  },
  server: {
    url: "https://opentick.jarv.dev",
    cleartext: false,
    allowNavigation: ["opentick.jarv.dev"],
  },
  plugins: {
    LocalNotifications: {
      iconColor: "#d45a3d",
    },
  },
};

export default config;
