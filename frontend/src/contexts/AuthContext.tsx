import React, { createContext, useContext, useState, useEffect } from 'react';
import { jwtDecode } from 'jwt-decode';
import { isSignInReturn, sessionClaims, type SessionClaims as JWTPayload } from './vipSession';

interface User {
  email: string;
  username: string;
  token: string;
  isVIP: boolean;
  permissions: string[];
  role?: string;
  roles?: string[];
}

interface AuthContextType {
  user: User | null;
  decodedToken: JWTPayload | null;
  isSuperAdmin: boolean;
  isAdmin: boolean;
  can: (permission: string) => boolean;
  hasRole: (role: string) => boolean;
  login: (userData: User) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [decodedToken, setDecodedToken] = useState<JWTPayload | null>(null);

  useEffect(() => {
    // A fresh Microsoft callback takes precedence over a cached account.
    if (isSignInReturn(window.location)) return;
    const token = localStorage.getItem('vip_token');
    const userData = localStorage.getItem('vip_user');
    
    if (token && userData) {
      try {
        const parsedUser = JSON.parse(userData);
        const decoded = sessionClaims(jwtDecode(token), parsedUser.email);
        setUser({ ...parsedUser, token, roles: decoded.roles, role: decoded.role });
        setDecodedToken(decoded);
      } catch (error) {
        console.error('Error parsing stored user data or token:', error);
        logout();
      }
    }
  }, []);

  const login = (userData: User) => {
    try {
      const decoded = sessionClaims(jwtDecode(userData.token), userData.email, true);
      localStorage.setItem('vip_token', userData.token);
      localStorage.setItem('vip_user', JSON.stringify({
        email: userData.email,
        username: userData.username,
        isVIP: userData.isVIP,
        permissions: userData.permissions,
        role: decoded.role,
        roles: decoded.roles
      }));
      setUser({ ...userData, roles: decoded.roles, role: decoded.role });
      setDecodedToken(decoded);
    } catch {
      logout();
      throw new Error('Invalid token');
    }
  };

  const logout = () => {
    setUser(null);
    setDecodedToken(null);
    localStorage.removeItem('vip_token');
    localStorage.removeItem('vip_user');
  };

  const isSuperAdmin = (): boolean => {
    if (!decodedToken) return false;
    
    const role = decodedToken.role?.toLowerCase();
    const roles = decodedToken.roles?.map(r => r.toLowerCase()) || [];
    
    return role === 'superadmin' || 
           role === 'super_admin' || 
           roles.includes('superadmin') || 
           roles.includes('super_admin') ||
           decodedToken.permissions?.includes('superadmin:*') ||
           false;
  };

  const isAdmin = (): boolean => {
    if (!decodedToken) return false;
    
    const role = decodedToken.role?.toLowerCase();
    const roles = decodedToken.roles?.map(r => r.toLowerCase()) || [];
    
    return role === 'admin' || 
           roles.includes('admin') ||
           decodedToken.permissions?.includes('admin:*') ||
           isSuperAdmin();
  };

  const can = (permission: string): boolean => {
    if (isSuperAdmin()) return true;
    if (!decodedToken) return false;
    
    const permissions = decodedToken.permissions || user?.permissions || [];
    
    return permissions.includes(permission) || 
           permissions.includes(permission.split(':')[0] + ':*') ||
           permissions.includes('*');
  };

  const hasRole = (role: string): boolean => {
    if (!decodedToken) return false;
    
    const userRole = decodedToken.role?.toLowerCase();
    const userRoles = decodedToken.roles?.map(r => r.toLowerCase()) || [];
    
    return userRole === role.toLowerCase() || userRoles.includes(role.toLowerCase());
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        decodedToken,
        isSuperAdmin: isSuperAdmin(),
        isAdmin: isAdmin(),
        can,
        hasRole,
        login,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
