namespace Server.Models;

public class RunHistory
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public string ClientRunId { get; set; } = string.Empty;
    public string ActId { get; set; } = string.Empty;
    public int PhaseReached { get; set; }
    public int RoundsSurvived { get; set; }
    public int FinalScore { get; set; }
    public string Result { get; set; } = string.Empty;
    public DateTime PlayedAt { get; set; }
    public DateTime ReceivedAt { get; set; } = DateTime.UtcNow;
    public string ValidationStatus { get; set; } = "VALID";
    public string ChecksumHash { get; set; } = string.Empty;

    public ApplicationUser User { get; set; } = null!;
}
