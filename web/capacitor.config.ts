import type { CapacitorConfig } from "@capacitor/cli";

const serverUrl = process.env.CAP_SERVER_URL?.trim().replace(/\/+$/, "");

const config: CapacitorConfig = {
  appId: "dev.jarv.opentick",
  appName: "OpenTick",
  webDir: "dist",
  android: {
    allowMixedContent: false,
  },
  server: serverUrl
    ? {
        url: serverUrl,
        cleartext: serverUrl.startsWith("http://"),
        allowNavigation: [new URL(serverUrl).hostname],
      }
    : {
        androidScheme: "https",
        cleartext: false,
      },
  plugins: {
    LocalNotifications: {
      iconColor: "#d45a3d",
    },
  },
};

export default config;
