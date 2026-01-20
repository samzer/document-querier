'use client';

import { LucideIcon, Loader2 } from 'lucide-react';

interface ActionCardProps {
  title: string;
  description: string;
  icon: LucideIcon;
  onClick?: () => void;
  disabled?: boolean;
  loading?: boolean;
  comingSoon?: boolean;
}

export default function ActionCard({
  title,
  description,
  icon: Icon,
  onClick,
  disabled = false,
  loading = false,
  comingSoon = false,
}: ActionCardProps) {
  const isDisabled = disabled || loading || comingSoon;

  return (
    <button
      onClick={onClick}
      disabled={isDisabled}
      className={`
        relative w-full p-4 text-left rounded-lg border transition-all
        ${
          isDisabled
            ? 'bg-gray-50 border-gray-200 cursor-not-allowed opacity-60'
            : 'bg-white border-gray-200 hover:border-primary-300 hover:shadow-sm cursor-pointer'
        }
      `}
    >
      {comingSoon && (
        <span className="absolute top-2 right-2 px-2 py-0.5 text-xs font-medium bg-gray-100 text-gray-500 rounded">
          Coming Soon
        </span>
      )}

      <div className="flex items-start space-x-3">
        <div
          className={`
            flex-shrink-0 p-2 rounded-lg
            ${isDisabled ? 'bg-gray-100 text-gray-400' : 'bg-primary-50 text-primary-600'}
          `}
        >
          {loading ? (
            <Loader2 className="h-5 w-5 animate-spin" />
          ) : (
            <Icon className="h-5 w-5" />
          )}
        </div>

        <div className="flex-1 min-w-0">
          <h3
            className={`text-sm font-medium ${
              isDisabled ? 'text-gray-400' : 'text-gray-900'
            }`}
          >
            {title}
          </h3>
          <p
            className={`mt-1 text-xs ${
              isDisabled ? 'text-gray-400' : 'text-gray-500'
            }`}
          >
            {description}
          </p>
        </div>
      </div>
    </button>
  );
}
