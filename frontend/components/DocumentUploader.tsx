'use client';

import { useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { Upload, FileText, AlertCircle } from 'lucide-react';

interface DocumentUploaderProps {
  onUpload: (files: File[]) => void;
  isUploading: boolean;
}

const ACCEPTED_TYPES = {
  'application/pdf': ['.pdf'],
  'text/plain': ['.txt'],
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
  'text/markdown': ['.md'],
};

export default function DocumentUploader({ onUpload, isUploading }: DocumentUploaderProps) {
  const onDrop = useCallback(
    (acceptedFiles: File[]) => {
      if (acceptedFiles.length > 0) {
        onUpload(acceptedFiles);
      }
    },
    [onUpload]
  );

  const { getRootProps, getInputProps, isDragActive, fileRejections } = useDropzone({
    onDrop,
    accept: ACCEPTED_TYPES,
    disabled: isUploading,
    maxSize: 50 * 1024 * 1024, // 50MB
  });

  return (
    <div className="space-y-2">
      <div
        {...getRootProps()}
        className={`
          border-2 border-dashed rounded-lg p-6 text-center cursor-pointer
          transition-colors duration-200
          ${isDragActive ? 'border-primary-500 bg-primary-50' : 'border-gray-300 hover:border-gray-400'}
          ${isUploading ? 'opacity-50 cursor-not-allowed' : ''}
        `}
      >
        <input {...getInputProps()} />
        <div className="flex flex-col items-center space-y-2">
          {isUploading ? (
            <>
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600" />
              <p className="text-sm text-gray-600">Uploading...</p>
            </>
          ) : (
            <>
              <Upload className="h-8 w-8 text-gray-400" />
              {isDragActive ? (
                <p className="text-sm text-primary-600 font-medium">Drop files here</p>
              ) : (
                <>
                  <p className="text-sm text-gray-600">
                    <span className="font-medium text-primary-600">Click to upload</span> or drag
                    and drop
                  </p>
                  <p className="text-xs text-gray-500">PDF, TXT, DOCX, MD (max 50MB)</p>
                </>
              )}
            </>
          )}
        </div>
      </div>

      {fileRejections.length > 0 && (
        <div className="flex items-start space-x-2 text-red-600 text-sm">
          <AlertCircle className="h-4 w-4 mt-0.5 flex-shrink-0" />
          <span>
            {fileRejections[0].errors[0].code === 'file-invalid-type'
              ? 'Invalid file type. Supported: PDF, TXT, DOCX, MD'
              : fileRejections[0].errors[0].message}
          </span>
        </div>
      )}
    </div>
  );
}
