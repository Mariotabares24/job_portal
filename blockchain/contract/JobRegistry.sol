// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

contract JobRegistry {
    struct JobRecord {
        uint256 jobId;
        string source;
        string title;
        string company;
        string descriptionHash;
        uint256 timestamp;
        bool flagged;
    }

    mapping(uint256 => JobRecord) public jobs;
    uint256 public jobCount;

    event JobLogged(
        uint256 indexed jobId,
        string source,
        string title,
        string company,
        string descriptionHash,
        uint256 timestamp,
        bool flagged
    );

    function logJob(
        uint256 _jobId,
        string calldata _source,
        string calldata _title,
        string calldata _company,
        string calldata _descriptionHash,
        bool _flagged
    ) external {
        jobs[_jobId] = JobRecord({
            jobId: _jobId,
            source: _source,
            title: _title,
            company: _company,
            descriptionHash: _descriptionHash,
            timestamp: block.timestamp,
            flagged: _flagged
        });
        jobCount++;

        emit JobLogged(
            _jobId,
            _source,
            _title,
            _company,
            _descriptionHash,
            block.timestamp,
            _flagged
        );
    }

    function getJob(uint256 _jobId) external view returns (JobRecord memory) {
        return jobs[_jobId];
    }
}
