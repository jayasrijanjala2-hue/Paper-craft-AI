import React from 'react';

const TYPE_META = {
  success: { label: 'Success', icon: '✓' },
  error: { label: 'Error', icon: '!' },
  warning: { label: 'Notice', icon: '⚠' },
  info: { label: 'Info', icon: 'i' },
};

/**
 * Dismissible notification banner for feedback messages (API errors, swap results, approvals).
 */
export default function Notification({ notifications, onDismiss }) {
  if (!notifications || notifications.length === 0) {
    return null;
  }

  return (
    <div className="notification-stack no-print" role="region" aria-live="polite" aria-label="Notifications">
      {notifications.map((note) => {
        const meta = TYPE_META[note.type] || TYPE_META.info;
        return (
          <div
            key={note.id}
            className={`notification notification--${note.type || 'info'}`}
            role={note.type === 'error' ? 'alert' : 'status'}
          >
            <span className="notification__icon" aria-hidden="true">
              {meta.icon}
            </span>
            <div className="notification__body">
              <strong className="notification__title">{note.title || meta.label}</strong>
              <p className="notification__message">{note.message}</p>
            </div>
            <button
              type="button"
              className="notification__close"
              onClick={() => onDismiss(note.id)}
              aria-label="Dismiss notification"
            >
              ×
            </button>
          </div>
        );
      })}
    </div>
  );
}
