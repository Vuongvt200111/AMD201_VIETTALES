using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Server.DTOs;
using Server.Services;
using System.Security.Claims;

namespace Server.Controllers;

[ApiController]
[Route("api/v1")]
public class SyncController : ControllerBase
{
    private readonly IAntiCheatService _antiCheatService;
    private readonly IRunHistoryService _runHistoryService;
    private readonly ILeaderboardService _leaderboardService;
    private readonly ILogger<SyncController> _logger;

    public SyncController(
        IAntiCheatService antiCheatService,
        IRunHistoryService runHistoryService,
        ILeaderboardService leaderboardService,
        ILogger<SyncController> logger)
    {
        _antiCheatService = antiCheatService;
        _runHistoryService = runHistoryService;
        _leaderboardService = leaderboardService;
        _logger = logger;
    }

    [HttpPost("sync/batch")]
    [Authorize]
    public async Task<IActionResult> SyncBatch([FromBody] BatchSyncRequest request)
    {
        if (request == null || request.Runs == null || !request.Runs.Any())
        {
            return BadRequest(new { message = "Invalid batch request" });
        }

        // Limit batch size
        if (request.Runs.Count > 50)
        {
            return BadRequest(new { message = "Batch size exceeds limit (50)" });
        }

        // Get user ID from JWT token
        var userIdClaim = User.FindFirst(ClaimTypes.NameIdentifier)?.Value;
        if (string.IsNullOrEmpty(userIdClaim) || !int.TryParse(userIdClaim, out var userId))
        {
            return Unauthorized(new { message = "Invalid user token" });
        }

        // Guard against stale JWT whose user no longer exists (e.g. after DB/volume reset)
        if (!await _runHistoryService.UserExistsAsync(userId))
        {
            _logger.LogWarning("Authenticated userId {UserId} not found in ApplicationUsers; requesting re-authentication", userId);
            return Unauthorized(new { message = "User account not found; please re-authenticate" });
        }

        var results = new List<RunSyncResult>();

        foreach (var run in request.Runs)
        {
            try
            {
                // 1. Validate with Anti-Cheat
                var validation = _antiCheatService.ValidateRun(run);

                if (!validation.IsValid)
                {
                    _logger.LogWarning("Anti-cheat failed for {ClientRunId}: {Status} - {Message}",
                        run.ClientRunId, validation.Status, validation.Message);

                    results.Add(new RunSyncResult
                    {
                        ClientRunId = run.ClientRunId,
                        Status = validation.Status,
                        Message = validation.Message
                    });
                    continue;
                }

                // 2. Save run history
                var savedRun = await _runHistoryService.SaveRunAsync(userId, run, "VALID");

                if (savedRun == null)
                {
                    results.Add(new RunSyncResult
                    {
                        ClientRunId = run.ClientRunId,
                        Status = "SERVER_ERROR",
                        Message = "Failed to save run"
                    });
                }
                else
                {
                    results.Add(new RunSyncResult
                    {
                        ClientRunId = run.ClientRunId,
                        Status = "SYNCED",
                        CloudRunId = savedRun.Id,
                        Message = "Accepted"
                    });
                }
            }
            catch (Microsoft.Data.SqlClient.SqlException ex) when (ex.Number == 2627 || ex.Number == 2601)
            {
                // Duplicate key violation
                _logger.LogInformation("Duplicate run detected: {ClientRunId}", run.ClientRunId);
                results.Add(new RunSyncResult
                {
                    ClientRunId = run.ClientRunId,
                    Status = "DUPLICATE",
                    Message = "Run already exists"
                });
            }
            catch (Microsoft.EntityFrameworkCore.DbUpdateException ex)
                when (ex.InnerException is Microsoft.Data.SqlClient.SqlException sqlEx && sqlEx.Number == 547)
            {
                _logger.LogWarning(ex, "Foreign key violation for userId {UserId}; requesting re-authentication", userId);
                return Unauthorized(new { message = "User account not found; please re-authenticate" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing run {ClientRunId}", run.ClientRunId);
                results.Add(new RunSyncResult
                {
                    ClientRunId = run.ClientRunId,
                    Status = "SERVER_ERROR",
                    Message = "Internal server error"
                });
            }
        }

        var response = new BatchSyncResponse
        {
            BatchId = request.BatchId,
            Success = true,
            Results = results
        };

        return Ok(response);
    }

    [HttpGet("sync/my-runs")]
    [Authorize]
    public async Task<IActionResult> GetMyRuns([FromQuery] int limit = 50)
    {
        var userIdClaim = User.FindFirst(ClaimTypes.NameIdentifier)?.Value;
        if (string.IsNullOrEmpty(userIdClaim) || !int.TryParse(userIdClaim, out var userId))
        {
            return Unauthorized(new { message = "Invalid user token" });
        }

        if (!await _runHistoryService.UserExistsAsync(userId))
        {
            return Unauthorized(new { message = "User account not found; please re-authenticate" });
        }

        var runs = await _runHistoryService.GetByUserIdAsync(userId, limit);
        var payload = runs.Select(r => new
        {
            cloud_run_id = r.Id,
            client_run_id = r.ClientRunId,
            act_id = r.ActId,
            phase_reached = r.PhaseReached,
            rounds_survived = r.RoundsSurvived,
            final_score = r.FinalScore,
            result = r.Result,
            played_at = r.PlayedAt.ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ"),
            checksum_hash = r.ChecksumHash
        }).ToList();

        return Ok(payload);
    }

    [HttpGet("leaderboard/top100")]
    public async Task<IActionResult> GetTop100()
    {
        var leaderboard = await _leaderboardService.GetTop100Async();
        return Ok(leaderboard);
    }

    [HttpGet("leaderboard/me")]
    [Authorize]
    public async Task<IActionResult> GetMyLeaderboard()
    {
        var userIdClaim = User.FindFirst(ClaimTypes.NameIdentifier)?.Value;
        if (string.IsNullOrEmpty(userIdClaim) || !int.TryParse(userIdClaim, out var userId))
        {
            return Unauthorized(new { message = "Invalid user token" });
        }

        if (!await _runHistoryService.UserExistsAsync(userId))
        {
            return Unauthorized(new { message = "User account not found; please re-authenticate" });
        }

        var personalBest = await _leaderboardService.GetPersonalBestAsync(userId);

        if (personalBest == null)
        {
            return Ok(new { message = "No valid runs found" });
        }

        return Ok(personalBest);
    }
}
