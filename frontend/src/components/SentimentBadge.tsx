interface SentimentBadgeProps {
  sentiment: "RECOMMENDED" | "NOT_RECOMMENDED" | "MENTIONED";
}

const SENTIMENT_CONFIG = {
  RECOMMENDED: {
    label: "Recommended",
    className: "bg-green-100 text-green-800 border border-green-200",
  },
  NOT_RECOMMENDED: {
    label: "Not Recommended",
    className: "bg-red-100 text-red-800 border border-red-200",
  },
  MENTIONED: {
    label: "Mentioned",
    className: "bg-gray-100 text-gray-700 border border-gray-200",
  },
};

export function SentimentBadge({ sentiment }: SentimentBadgeProps) {
  const config = SENTIMENT_CONFIG[sentiment];

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${config.className}`}
    >
      {config.label}
    </span>
  );
}
