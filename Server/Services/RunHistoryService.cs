using Server.Data;
using Server.DTOs;
using Server.Models;
using Microsoft.EntityFrameworkCore;
using System.Globalization;

namespace Server.Services;

public interface IRunHistoryService
{
    Task<bool> UserExistsAsync(int userId);
    Task<RunHistory?> SaveRunAsync(int userId, RunSyncDto runDto, string validationStatus);
    Task<List<RunHistory>> GetByUserIdAsync(int userId, int limit = 50);
}

public class RunHistoryService : IRunHistoryService
{
    private readonly ApplicationDbContext _db;

    public RunHistoryService(ApplicationDbContext db)
    {
        _db = db;
    }

    public async Task<bool> UserExistsAsync(int userId)
    {
        return await _db.ApplicationUsers.AnyAsync(u => u.Id == userId);
    }

    public async Task<RunHistory?> SaveRunAsync(int userId, RunSyncDto runDto, string validationStatus)
    {
        // Check for duplicate
        var existing = await _db.RunHistories
            .FirstOrDefaultAsync(r => r.UserId == userId && r.ClientRunId == runDto.ClientRunId);

        if (existing != null)
        {
            return existing; // Duplicate, return existing
        }

        // Parse played_at as UTC ISO-8601
        var playedAt = DateTime.TryParse(
            runDto.PlayedAt,
            CultureInfo.InvariantCulture,
            DateTimeStyles.AdjustToUniversal | DateTimeStyles.AssumeUniversal,
            out var parsed)
            ? parsed
            : DateTime.UtcNow;

        var run = new RunHistory
        {
            UserId = userId,
            ClientRunId = runDto.ClientRunId,
            ActId = runDto.ActId,
            PhaseReached = runDto.PhaseReached,
            RoundsSurvived = runDto.RoundsSurvived,
            FinalScore = runDto.FinalScore,
            Result = runDto.Result,
            PlayedAt = playedAt,
            ReceivedAt = DateTime.UtcNow,
            ValidationStatus = validationStatus,
            ChecksumHash = runDto.ChecksumHash
        };

        _db.RunHistories.Add(run);
        await _db.SaveChangesAsync();

        // Update user total score if valid
        if (validationStatus == "VALID")
        {
            var user = await _db.ApplicationUsers.FindAsync(userId);
            if (user != null)
            {
                user.TotalScore += runDto.FinalScore;
                user.UpdatedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();
            }
        }

        return run;
    }

    public async Task<List<RunHistory>> GetByUserIdAsync(int userId, int limit = 50)
    {
        var safeLimit = Math.Clamp(limit, 1, 100);
        return await _db.RunHistories
            .Where(r => r.UserId == userId && r.ValidationStatus == "VALID")
            .OrderByDescending(r => r.PlayedAt)
            .Take(safeLimit)
            .ToListAsync();
    }
}
