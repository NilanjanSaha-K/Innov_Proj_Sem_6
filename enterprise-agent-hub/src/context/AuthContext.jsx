import { createContext, useContext, useState, useEffect } from "react";

const AuthContext = createContext();

export function useAuth() {
  return useContext(AuthContext);
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [role, setRole] = useState(null);
  const [isSuperAdmin, setIsSuperAdmin] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const checkSession = async () => {
      try {
        const response = await fetch('/api/me');
        if (response.ok) {
          const data = await response.json();
          if (data.isLoggedIn) {
            setUser({ 
              email: data.email, 
              uid: data.uid, 
              displayName: data.displayName,
              companyUuid: data.companyUuid 
            });
            setRole(data.role);
            setIsSuperAdmin(data.isSuperAdmin);
          }
        }
      } catch (error) {
        console.error("Session check failed", error);
      } finally {
        setLoading(false);
      }
    };
    checkSession();
  }, []);

  const login = async (email, password, companyUuid) => {
    try {
      const response = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ email, password, companyUuid }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || "Login failed");
      }

      const data = await response.json();
      setRole(data.role);
      setIsSuperAdmin(data.isSuperAdmin || false);
      setUser({ email });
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
      setIsSuperAdmin(false);
      await fetch('/api/logout', { method: 'POST' });
    } catch (error) {
      console.error("Logout failed", error);
    }
  };

  const value = {
    user,
    role,
    isSuperAdmin,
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