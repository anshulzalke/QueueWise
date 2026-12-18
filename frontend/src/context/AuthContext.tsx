import React, { createContext, useContext, useEffect, useState } from "react";
import { fetchMe, loginUser, registerBusiness } from "../api/auth";
import type { BusinessSummary, User } from "../types";

interface AuthContextValue {
  user: User | null;
  business: BusinessSummary | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    business_name: string;
    business_slug?: string;
    owner_name: string;
    email: string;
    password: string;
  }) => Promise<void>;
  logout: () => void;
  refreshAuth: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [business, setBusiness] = useState<BusinessSummary | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshAuth = async () => {
    const token = localStorage.getItem("qw_token");
    if (!token) {
      setUser(null);
      setBusiness(null);
      setLoading(false);
      return;
    }
    try {
      const data = await fetchMe();
      setUser(data.user);
      setBusiness(data.business);
    } catch {
      localStorage.removeItem("qw_token");
      setUser(null);
      setBusiness(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void refreshAuth();
  }, []);

  const login = async (email: string, password: string) => {
    const res = await loginUser({ email, password });
    localStorage.setItem("qw_token", res.access_token);
    setUser(res.user);
    setBusiness(res.business);
  };

  const register = async (payload: {
    business_name: string;
    business_slug?: string;
    owner_name: string;
    email: string;
    password: string;
  }) => {
    const res = await registerBusiness(payload);
    localStorage.setItem("qw_token", res.access_token);
    setUser(res.user);
    setBusiness(res.business);
  };

  const logout = () => {
    localStorage.removeItem("qw_token");
    setUser(null);
    setBusiness(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, business, loading, login, register, logout, refreshAuth }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
