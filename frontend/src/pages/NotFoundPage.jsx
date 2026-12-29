import React from "react";
import { Link } from "react-router-dom";
import { FileQuestion } from "lucide-react";

export default function NotFoundPage() {
  return (
    <div className="min-h-screen bg-[#F5F7FA] dark:bg-[#0F172A] flex items-center justify-center p-6">
      <div className="card p-8 max-w-md w-full text-center space-y-4">
        <div className="w-12 h-12 rounded-full bg-slate-100 dark:bg-slate-800 text-muted flex items-center justify-center mx-auto">
          <FileQuestion className="w-6 h-6" />
        </div>
        <h1 className="text-lg font-semibold">Page Not Found</h1>
        <p className="text-sm text-muted">
          The page you requested does not exist or may have been moved.
        </p>
        <Link to="/dashboard" className="btn-primary">
          Go to Dashboard
        </Link>
      </div>
    </div>
  );
}
