import React, { createContext, useContext, useState, useEffect } from 'react';
import { jwtDecode } from 'jwt-decode';

interface JWTPayload {
  email: string;
  username?: string;
  role?: string;
  roles?: string[];
  permissions?: string[];
  exp?: number;
  iss?: string;
  aud?: string;
}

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
    const token = localStorage.getItem('vip_token');
    const userData = localStorage.getItem('vip_user');
    
    if (token && userData) {
      try {
        const parsedUser = JSON.parse(userData);
        const decoded = jwtDecode<JWTPayload>(token);
        
        if (decoded.exp && decoded.exp * 1000 < Date.now()) {
          logout();
          return;
        }
        
        setUser({ ...parsedUser, token });
        setDecodedToken(decoded);
      } catch (error) {
        console.error('Error parsing stored user data or token:', error);
        logout();
      }
    }
  }, []);

  const login = (userData: User) => {
    try {
      const decoded = jwtDecode<JWTPayload>(userData.token);
      setUser(userData);
      setDecodedToken(decoded);
      localStorage.setItem('vip_token', userData.token);
      localStorage.setItem('vip_user', JSON.stringify({
        email: userData.email,
        username: userData.username,
        isVIP: userData.isVIP,
        permissions: userData.permissions,
        role: decoded.role,
        roles: decoded.roles
      }));
    } catch (error) {
      console.error('Error decoding JWT token:', error);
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
