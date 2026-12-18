import { useCallback, useState } from "react";

export function useBrowserNotifications() {
  const supported = typeof window !== "undefined" && "Notification" in window;
  const [permission, setPermission] = useState<NotificationPermission>(
    supported ? Notification.permission : "denied"
  );

  const requestPermission = useCallback(async () => {
    if (!supported) return "denied" as NotificationPermission;
    const result = await Notification.requestPermission();
    setPermission(result);
    return result;
  }, [supported]);

  const sendBrowserNotification = useCallback(
    (title: string, body: string) => {
      if (!supported || permission !== "granted") return;
      try {
        new Notification(title, { body });
      } catch {
        // ignore environments where Notification constructor is restricted
      }
    },
    [permission, supported]
  );

  return {
    supported,
    permission,
    requestPermission,
    sendBrowserNotification,
  };
}
