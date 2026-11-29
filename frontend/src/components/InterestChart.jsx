// "Audience interest" on the presenter page (US11): votes per AI category as bars,
// so the presenter sees at a glance which topics the audience cares about most.
// It updates live with the question list.
import { CATEGORIES } from "../categories";
import { UNSORTED, barWidth, interestByCategory } from "../interest";

function InterestChart({ questions }) {
  const rows = interestByCategory(questions, CATEGORIES);
  const totalVotes = rows.reduce((sum, row) => sum + row.votes, 0);

  return (
    <section className="box">
      <h3>Audience interest</h3>
      {rows.length === 0 ? (
        <p className="hint">The chart appears with the first questions.</p>
      ) : (
        <>
          <p className="hint">
            Votes per category · {totalVotes} {totalVotes === 1 ? "vote" : "votes"} in total
          </p>
          <ul className="interest-chart">
            {rows.map((row) => (
              <li key={row.category}>
                <span className="interest-label">{row.category}</span>
                <span className="interest-track">
                  <span
                    className={`interest-bar bar-${
                      row.category === UNSORTED ? "unsorted" : row.category.toLowerCase()
                    }`}
                    style={{ width: `${barWidth(row.votes, rows)}%` }}
                  />
                </span>
                <span className="interest-value">
                  {row.votes} <small>({row.questions} q.)</small>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

export default InterestChart;
