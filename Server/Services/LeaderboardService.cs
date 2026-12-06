using Server.Data;
using Server.DTOs;
using Microsoft.EntityFrameworkCore;

namespace Server.Services;

public interface ILeaderboardService
{
    Task<List<LeaderboardEntryDto>> GetTop100Async();
    Task<LeaderboardEntryDto?> GetPersonalBestAsync(int userId);
}

public class LeaderboardService : ILeaderboardService
{
    private readonly ApplicationDbContext _db;

    public LeaderboardService(ApplicationDbContext db)
    {
        _db = db;
    }

    public async Task<List<LeaderboardEntryDto>> GetTop100Async()
    {
        var entries = await _db.RunHistories
            .Where(r => r.ValidationStatus == "VALID" && r.Result == "WIN")
            .OrderByDescending(r => r.FinalScore)
            .Take(100)
            .Select(r => new { r.User.UserName, r.User.PlayerName, r.FinalScore, r.ActId, r.Id })
            .ToListAsync();

        var result = new List<LeaderboardEntryDto>();
        for (int i = 0; i < entries.Count; i++)
        {
            result.Add(new LeaderboardEntryDto
            {
                UserName = entries[i].UserName,
                PlayerName = entries[i].PlayerName,
                FinalScore = entries[i].FinalScore,
                ActId = entries[i].ActId,
                Rank = i + 1
            });
        }

        return result;
    }

    public async Task<LeaderboardEntryDto?> GetPersonalBestAsync(int userId)
    {
        var best = await _db.RunHistories
            .Where(r => r.UserId == userId && r.ValidationStatus == "VALID" && r.Result == "WIN")
            .OrderByDescending(r => r.FinalScore)
            .Select(r => new { r.User.UserName, r.User.PlayerName, r.FinalScore, r.ActId })
            .FirstOrDefaultAsync();

        if (best == null) return null;

        // Get rank
        var rank = await _db.RunHistories
            .Where(r => r.ValidationStatus == "VALID" && r.Result == "WIN" && r.FinalScore > best.FinalScore)
            .CountAsync();

        return new LeaderboardEntryDto
        {
            UserName = best.UserName,
            PlayerName = best.PlayerName,
            FinalScore = best.FinalScore,
            ActId = best.ActId,
            Rank = rank + 1
        };
    }
}
