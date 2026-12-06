using Server.DTOs;
using System.Globalization;
using System.Security.Cryptography;
using System.Text;

namespace Server.Services;

public interface IAntiCheatService
{
    ValidationResult ValidateRun(RunSyncDto runDto);
}

public class ValidationResult
{
    public string Status { get; set; } = "VALID";
    public string Message { get; set; } = string.Empty;
    public bool IsValid => Status == "VALID";
}

public class AntiCheatService : IAntiCheatService
{
    private readonly string _secretSalt;
    // Plausibility bounds matching Act 1 rules (12 + 20 + 13 + 3 Sudden Death = 48 max turns)
    private const int MaxPlausibleScore = 150000;
    private const int MaxPlausibleRounds = 60;
    private const int Phase1TargetScore = 3600;
    private const int MaxFutureSkewMinutes = 10;

    public AntiCheatService(IConfiguration config)
    {
        _secretSalt = config["AntiCheat:SecretSalt"] ?? "ThanhGiong_Act1_Offline_2026_SecureSalt";
    }

    public ValidationResult ValidateRun(RunSyncDto runDto)
    {
        // 1. Check required fields
        if (string.IsNullOrWhiteSpace(runDto.ClientRunId))
            return new ValidationResult { Status = "INVALID_DATA", Message = "Missing client_run_id" };

        if (string.IsNullOrWhiteSpace(runDto.ActId))
            return new ValidationResult { Status = "INVALID_DATA", Message = "Missing act_id" };

        if (string.IsNullOrWhiteSpace(runDto.Result))
            return new ValidationResult { Status = "INVALID_DATA", Message = "Missing result" };

        // 2. Check valid result
        var normalizedResult = runDto.Result.Trim().ToUpperInvariant();
        var validResults = new[] { "WIN", "LOSE", "ABANDONED" };
        if (!validResults.Contains(normalizedResult))
            return new ValidationResult { Status = "INVALID_DATA", Message = $"Invalid result: {runDto.Result}" };

        // 3. Check valid phase (1-3)
        if (runDto.PhaseReached < 1 || runDto.PhaseReached > 3)
            return new ValidationResult { Status = "INVALID_DATA", Message = $"Invalid phase: {runDto.PhaseReached}" };

        // 4. Check plausible score & rounds bounds (block impossible score/turn tampering)
        if (runDto.FinalScore < 0 || runDto.FinalScore > MaxPlausibleScore)
            return new ValidationResult { Status = "INVALID_DATA", Message = $"Implausible score: {runDto.FinalScore}" };

        if (runDto.RoundsSurvived < 0 || runDto.RoundsSurvived > MaxPlausibleRounds)
            return new ValidationResult { Status = "INVALID_DATA", Message = $"Implausible rounds: {runDto.RoundsSurvived}" };

        // 5. Cross-field gameplay consistency (WIN requires reaching Phase 3 and meeting the Phase 1 score threshold)
        if (normalizedResult == "WIN")
        {
            if (runDto.PhaseReached != 3)
                return new ValidationResult { Status = "INVALID_DATA", Message = "WIN requires Phase 3 completion" };
            if (runDto.RoundsSurvived < 3)
                return new ValidationResult { Status = "INVALID_DATA", Message = "WIN with implausibly few rounds" };
            if (runDto.FinalScore < Phase1TargetScore)
                return new ValidationResult { Status = "INVALID_DATA", Message = "WIN score below Phase 1 threshold" };
        }
        else if (runDto.PhaseReached >= 2 && normalizedResult != "ABANDONED" && runDto.FinalScore < Phase1TargetScore)
        {
            return new ValidationResult { Status = "INVALID_DATA", Message = "Phase >= 2 score below Phase 1 threshold" };
        }

        // 6. Clock Skew Guard: reject timestamps more than 10 minutes in the future
        if (DateTime.TryParse(
            runDto.PlayedAt,
            CultureInfo.InvariantCulture,
            DateTimeStyles.AdjustToUniversal | DateTimeStyles.AssumeUniversal,
            out var playedAtUtc))
        {
            if (playedAtUtc > DateTime.UtcNow.AddMinutes(MaxFutureSkewMinutes))
                return new ValidationResult { Status = "INVALID_DATA", Message = "PlayedAt timestamp is too far in the future" };
        }

        // 7. Verify SHA-256 checksum
        var expectedChecksum = GenerateChecksum(
            runDto.ActId,
            runDto.FinalScore,
            runDto.Result,
            runDto.PlayedAt
        );

        if (!string.Equals(runDto.ChecksumHash, expectedChecksum, StringComparison.OrdinalIgnoreCase))
            return new ValidationResult { Status = "INVALID_CHECKSUM", Message = "Checksum mismatch" };

        return new ValidationResult { Status = "VALID", Message = "Accepted" };
    }

    private string GenerateChecksum(string actId, int finalScore, string result, string playedAt)
    {
        var rawPayload = $"{actId}_{finalScore}_{result}_{playedAt}_{_secretSalt}";
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(rawPayload));
        return BitConverter.ToString(bytes).Replace("-", "").ToLower();
    }
}
