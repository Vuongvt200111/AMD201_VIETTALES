using System.ComponentModel.DataAnnotations;

namespace Server.DTOs;

public class BatchSyncRequest
{
    public string BatchId { get; set; } = string.Empty;
    public string ClientVersion { get; set; } = string.Empty;
    public List<RunSyncDto> Runs { get; set; } = new();
}

public class RunSyncDto
{
    public string ClientRunId { get; set; } = string.Empty;
    public string ActId { get; set; } = string.Empty;
    public int PhaseReached { get; set; }
    public int RoundsSurvived { get; set; }
    public int FinalScore { get; set; }
    public string Result { get; set; } = string.Empty;
    public string PlayedAt { get; set; } = string.Empty;
    public string ChecksumHash { get; set; } = string.Empty;
}

public class BatchSyncResponse
{
    public string BatchId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public List<RunSyncResult> Results { get; set; } = new();
}

public class RunSyncResult
{
    public string ClientRunId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public int? CloudRunId { get; set; }
    public string Message { get; set; } = string.Empty;
}

public class LeaderboardEntryDto
{
    public string UserName { get; set; } = string.Empty;
    public string PlayerName { get; set; } = string.Empty;
    public int FinalScore { get; set; }
    public string ActId { get; set; } = string.Empty;
    public int Rank { get; set; }
}
