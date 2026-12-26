// "Audience interest" on the presenter page (US11): votes per AI category as bars,
// so the presenter sees at a glance which topics the audience cares about most.
// It updates live with the question list.
import { CATEGORIES } from "../categories";
import { barWidth, interestByCategory } from "../interest";
import { topFive } from "../sortQuestions";

function InterestChart({ questions }) {
  const rows = interestByCategory(questions, CATEGORIES);
  const [topQuestion] = topFive(questions);
  const totalVotes = rows.reduce((sum, row) => sum + row.votes, 0);

  const barRows = totalVotes > 0 ? rows : rows.map((row) => ({ votes: row.questions }));

  return (
    <section className="box">
      <h3>Audience interest</h3>
      {topQuestion && (
        <div className="interest-top-question">
          <div className="interest-row-heading">
            <strong>Most upvoted question</strong>
            <span className="interest-value">
              {topQuestion.votes} {topQuestion.votes === 1 ? "vote" : "votes"}
            </span>
          </div>
          <p className="question-text">{topQuestion.text}</p>
        </div>
      )}
      {rows.length === 0 ? (
        <p className="hint">Audience votes will appear here once people ask questions.</p>
      ) : (
        <>
          <p className="hint">
            {totalVotes === 0
              ? "No votes yet · Bars show questions by category"
              : `Votes by category · ${totalVotes} ${totalVotes === 1 ? "vote" : "votes"} total`}
          </p>
          <ul className="interest-chart" role="list">
            {rows.map((row, index) => (
              <li key={row.category}>
                <div className="interest-row-heading">
                  <span className="interest-label">{row.category}</span>{" "}
                  <span className="interest-value">
                    <strong>{row.votes} {row.votes === 1 ? "vote" : "votes"}</strong>
                    {" · "}
                    {row.questions} {row.questions === 1 ? "question" : "questions"}
                  </span>
                </div>
                <span className="interest-track" aria-hidden="true">
                  <span
                    className="interest-bar"
                    style={{ width: `${barWidth(barRows[index].votes, barRows)}%` }}
                  />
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
