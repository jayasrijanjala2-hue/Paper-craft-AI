import React, { useEffect, useState } from 'react';

/**
 * Displays a single question card with source badges, suggested answer,
 * One-Click Swap button, and Approve/Reject controls for pending AI questions.
 */
export default function QuestionCard({
  question,
  index,
  isSwapping,
  isReviewing,
  onSwap,
  onApprove,
  onReject,
}) {
  const isAI = question.source === 'ai_generated';
  const isPending = isAI && question.review_status === 'pending';
  const [showAnswer, setShowAnswer] = useState(isPending);

  // When a card is swapped to a newly generated pending AI question, reveal the answer for review
  useEffect(() => {
    if (question.source === 'ai_generated' && question.review_status === 'pending') {
      setShowAnswer(true);
    }
  }, [question.id, question.source, question.review_status]);

  const difficultyClass = `badge--diff-${question.difficulty.toLowerCase()}`;

  return (
    <article
      className={`question-card ${isAI ? 'question-card--ai' : 'question-card--db'} ${
        isPending ? 'question-card--pending' : ''
      } ${isSwapping ? 'question-card--loading' : ''}`}
      aria-busy={isSwapping || isReviewing}
    >
      <div className="question-card__header">
        <div className="question-card__meta">
          <span className="question-number">Q{index + 1}</span>
          <span className="badge badge--marks">
            {question.marks} {question.marks === 1 ? 'mark' : 'marks'}
          </span>
          <span className={`badge ${difficultyClass}`}>{question.difficulty}</span>
          <span className="badge badge--unit">{question.unit}</span>
        </div>

        <div className="question-card__sources">
          <span className={`badge ${isAI ? 'badge--ai' : 'badge--db'}`}>
            {isAI ? 'AI Generated' : 'Database'}
          </span>
          {isAI && (
            <span
              className={`badge ${
                isPending ? 'badge--pending' : 'badge--approved'
              }`}
            >
              {isPending ? 'Pending Review' : 'Approved'}
            </span>
          )}
        </div>
      </div>

      <div className="question-card__body">
        <p className="question-text">{question.question}</p>

        <div className="answer-section no-print">
          <button
            type="button"
            className="answer-toggle"
            onClick={() => setShowAnswer((prev) => !prev)}
            aria-expanded={showAnswer}
          >
            {showAnswer ? 'Hide Suggested Answer' : 'Show Suggested Answer'}
          </button>

          {showAnswer && (
            <div className="answer-box">
              <span className="answer-box__label">Suggested Answer</span>
              <p className="answer-box__text">{question.answer}</p>
            </div>
          )}
        </div>
      </div>

      <div className="question-card__footer no-print">
        <div className="review-actions">
          {isPending && (
            <>
              <button
                type="button"
                className="btn btn--approve btn--sm"
                onClick={() => onApprove(question)}
                disabled={isReviewing || isSwapping}
              >
                {isReviewing ? (
                  <>
                    <span className="spinner spinner--sm" aria-hidden="true" />
                    Saving...
                  </>
                ) : (
                  '✓ Approve & Save'
                )}
              </button>
              <button
                type="button"
                className="btn btn--reject btn--sm"
                onClick={() => onReject(question)}
                disabled={isReviewing || isSwapping}
              >
                ✕ Reject
              </button>
            </>
          )}
          {isAI && !isPending && (
            <span className="saved-note">Saved to question bank</span>
          )}
        </div>

        <button
          type="button"
          className="btn btn--swap btn--sm"
          onClick={() => onSwap(question)}
          disabled={isSwapping || isReviewing}
          title="Replace only this question while preserving unit, marks, and difficulty"
        >
          {isSwapping ? (
            <>
              <span className="spinner spinner--sm spinner--dark" aria-hidden="true" />
              Swapping...
            </>
          ) : (
            '⇄ Swap Question'
          )}
        </button>
      </div>
    </article>
  );
}
