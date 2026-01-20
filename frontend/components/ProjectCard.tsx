'use client';

import { FolderOpen, FileText, Trash2, Clock } from 'lucide-react';
import { Project } from '@/types';

interface ProjectCardProps {
  project: Project;
  onClick: () => void;
  onDelete: (e: React.MouseEvent) => void;
}

export default function ProjectCard({ project, onClick, onDelete }: ProjectCardProps) {
  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  };

  return (
    <div
      onClick={onClick}
      className="group relative bg-white rounded-xl border border-gray-200 p-5 hover:border-primary-300 hover:shadow-md transition-all cursor-pointer"
    >
      {/* Delete button */}
      <button
        onClick={onDelete}
        className="absolute top-3 right-3 p-2 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded-lg opacity-0 group-hover:opacity-100 transition-all"
        title="Delete project"
      >
        <Trash2 className="h-4 w-4" />
      </button>

      {/* Icon */}
      <div className="h-12 w-12 bg-primary-50 rounded-lg flex items-center justify-center mb-4">
        <FolderOpen className="h-6 w-6 text-primary-600" />
      </div>

      {/* Title */}
      <h3 className="text-lg font-semibold text-gray-900 mb-1 pr-8 truncate">
        {project.name}
      </h3>

      {/* Description */}
      {project.description && (
        <p className="text-sm text-gray-500 mb-3 line-clamp-2">
          {project.description}
        </p>
      )}

      {/* Footer */}
      <div className="flex items-center justify-between text-xs text-gray-400 mt-4 pt-3 border-t border-gray-100">
        <div className="flex items-center space-x-1">
          <FileText className="h-3.5 w-3.5" />
          <span>{project.document_count} document{project.document_count !== 1 ? 's' : ''}</span>
        </div>
        <div className="flex items-center space-x-1">
          <Clock className="h-3.5 w-3.5" />
          <span>{formatDate(project.updated_at)}</span>
        </div>
      </div>
    </div>
  );
}
