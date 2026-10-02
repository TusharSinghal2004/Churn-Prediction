import React, { useState, useEffect } from 'react';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';
import { X, AlertCircle } from 'lucide-react';

export function cn(...inputs) {
  return twMerge(clsx(inputs));
}

export const Button = React.forwardRef(({ className, variant = 'primary', size = 'md', children, ...props }, ref) => {
  const base = "inline-flex items-center justify-center rounded-md font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:opacity-50 disabled:pointer-events-none ring-offset-background";
  const variants = {
    primary: "bg-blue-600 text-white hover:bg-blue-700",
    secondary: "bg-slate-100 text-slate-900 hover:bg-slate-200",
    outline: "border border-slate-300 hover:bg-slate-50",
    ghost: "hover:bg-slate-100",
    danger: "bg-red-600 text-white hover:bg-red-700",
  };
  const sizes = {
    sm: "h-8 px-3 text-sm",
    md: "h-10 px-4 py-2",
    lg: "h-11 px-8",
    icon: "h-10 w-10",
  };
  return (
    <button ref={ref} className={cn(base, variants[variant], sizes[size], className)} {...props}>
      {children}
    </button>
  );
});
Button.displayName = "Button";

export const Card = ({ className, children, ...props }) => (
  <div className={cn("bg-white rounded-lg border border-slate-200 shadow-sm", className)} {...props}>
    {children}
  </div>
);
export const CardHeader = ({ className, ...props }) => <div className={cn("px-6 py-4 border-b border-slate-100", className)} {...props} />;
export const CardTitle = ({ className, ...props }) => <h3 className={cn("text-lg font-semibold leading-none tracking-tight", className)} {...props} />;
export const CardContent = ({ className, ...props }) => <div className={cn("p-6", className)} {...props} />;

export const Badge = ({ className, variant = 'default', children, ...props }) => {
  const variants = {
    default: "bg-slate-100 text-slate-800",
    success: "bg-green-100 text-green-800",
    warning: "bg-yellow-100 text-yellow-800",
    danger: "bg-red-100 text-red-800",
  };
  return (
    <span className={cn("inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold", variants[variant], className)} {...props}>
      {children}
    </span>
  );
};

export const Table = ({ className, children, ...props }) => (
  <div className="w-full overflow-auto">
    <table className={cn("w-full caption-bottom text-sm", className)} {...props}>
      {children}
    </table>
  </div>
);
export const TableHeader = ({ className, ...props }) => <thead className={cn("[&_tr]:border-b bg-slate-50", className)} {...props} />;
export const TableBody = ({ className, ...props }) => <tbody className={cn("[&_tr:last-child]:border-0", className)} {...props} />;
export const TableRow = ({ className, ...props }) => <tr className={cn("border-b border-slate-200 transition-colors hover:bg-slate-50/50 data-[state=selected]:bg-slate-50", className)} {...props} />;
export const TableHead = ({ className, ...props }) => <th className={cn("h-12 px-4 text-left align-middle font-medium text-slate-500", className)} {...props} />;
export const TableCell = ({ className, ...props }) => <td className={cn("p-4 align-middle", className)} {...props} />;

export const Drawer = ({ isOpen, onClose, title, children }) => {
  if (!isOpen) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/50 backdrop-blur-sm">
      <div className="w-full max-w-md h-full bg-white shadow-2xl animate-in slide-in-from-right duration-300 flex flex-col">
        <div className="flex items-center justify-between p-4 border-b">
          <h2 className="text-lg font-semibold">{title}</h2>
          <Button variant="ghost" size="icon" onClick={onClose}><X className="w-4 h-4" /></Button>
        </div>
        <div className="p-4 flex-1 overflow-y-auto">
          {children}
        </div>
      </div>
    </div>
  );
};

export const Skeleton = ({ className, ...props }) => (
  <div className={cn("animate-pulse rounded-md bg-slate-200", className)} {...props} />
);

export const EmptyState = ({ title, description, icon, action }) => (
  <div className="flex flex-col items-center justify-center p-8 text-center bg-slate-50 rounded-lg border border-dashed border-slate-300">
    {icon && <div className="text-slate-400 mb-4">{icon}</div>}
    <h3 className="text-lg font-semibold text-slate-900 mb-1">{title}</h3>
    <p className="text-sm text-slate-500 mb-4 max-w-sm">{description}</p>
    {action}
  </div>
);

export const ErrorState = ({ title = "Something went wrong", message, action }) => (
  <div className="flex flex-col items-center justify-center p-8 text-center bg-red-50 rounded-lg border border-red-200 text-red-800">
    <AlertCircle className="w-8 h-8 text-red-500 mb-3" />
    <h3 className="text-lg font-semibold mb-1">{title}</h3>
    <p className="text-sm text-red-600 mb-4">{message}</p>
    {action}
  </div>
);

// Very basic toast
export const Toast = ({ message, type = 'info', onClose }) => {
  useEffect(() => {
    const timer = setTimeout(onClose, 3000);
    return () => clearTimeout(timer);
  }, [onClose]);
  
  const bg = type === 'error' ? 'bg-red-600' : type === 'success' ? 'bg-green-600' : 'bg-slate-800';
  return (
    <div className={cn("fixed bottom-4 right-4 text-white px-4 py-2 rounded shadow-lg animate-in fade-in slide-in-from-bottom-4 z-50", bg)}>
      {message}
    </div>
  );
};
