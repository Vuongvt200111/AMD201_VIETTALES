namespace Server.Models;

public class ApplicationUser
{
    public int Id { get; set; }
    public string UserName { get; set; } = string.Empty;
    public string PlayerName { get; set; } = string.Empty;
    public string PasswordHash { get; set; } = string.Empty;
    public int TotalScore { get; set; } = 0;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    public ICollection<RunHistory> RunHistories { get; set; } = new List<RunHistory>();
}
