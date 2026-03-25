import { createContext, useContext, useState } from "react";

const AuthContext = createContext();

export function useAuth() {
  return useContext(AuthContext);
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [role, setRole] = useState(null); // 'ADMIN', 'EMPLOYEE', or 'PUBLIC'
  const [loading, setLoading] = useState(false);

  const login = async (email, password) => {
    try {
      // Use the Vite proxy by starting with /api
      const response = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || "Login failed");
      }

      const data = await response.json();
      setRole(data.role);
      setUser({ email }); // Just store email as user
      return data;
    } catch (error) {
      console.error("Login Error:", error);
      throw error;
    }
  };

  const logout = async () => {
    try {
      setUser(null);
      setRole(null);
      await fetch('/api/logout', { method: 'POST' });
    } catch (error) {
      console.error("Logout failed", error);
    }
  };

  const value = {
    user,
    role,
    login,
    logout,
    loading
  };

  return (
    <AuthContext.Provider value={value}>
      {!loading && children}
    </AuthContext.Provider>
  );
}