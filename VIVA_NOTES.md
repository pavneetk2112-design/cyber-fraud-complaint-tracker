# Presentation flow (5-7 min)
1. **Problem:** Cyber fraud complaints are varied (different evidence, many status updates) and scammers repeat.
2. **Why MongoDB (not MySQL):** flexible schema (evidence differs per complaint), embedded arrays (evidence, statusHistory) avoid joins, easy to add fields.
3. **Data model:** open app -> "Data Model" page. Embedded = scammer, evidence[], statusHistory[]. Normalized = victims (one victim -> many complaints).
4. **Live demo:** Dashboard (aggregation) -> Register complaint -> Case Tracking (update status = $set + $push, $lookup join) -> Repeat Scammers ($group + $match) -> Search & Filter (operators, $elemMatch) -> Index Performance (COLLSCAN vs IXSCAN).
5. **Shell practicals:** show `practicals/` scripts in mongosh.
6. **Conclusion:** MongoDB suits semi-structured, fast-changing data; sharding/replication give scalability + availability.

# Likely viva questions
- **What is NoSQL? Why use it?** Non-relational DB for flexible schema, big/unstructured data, horizontal scaling.
- **CAP theorem?** A distributed DB can guarantee only two of Consistency, Availability, Partition tolerance. MongoDB is CP by default.
- **What is BSON?** Binary JSON - MongoDB's storage format; supports extra types (Date, ObjectId, int/long).
- **Embedded vs normalized - why both here?** Evidence/status belong to one complaint -> embed (fast reads). Victim is shared across complaints -> reference (no duplication).
- **What does `$lookup` do?** Left outer join between collections inside aggregation.
- **What is an index? Proof it helps?** Sorted structure for fast lookup. Index Performance page: COLLSCAN examines all docs, IXSCAN only matching ones.
- **How is repeat scammer detected?** `$group` by scammer.phone, `$sum` count, `$match` count >= n.
- **Replica set?** Group of mongod copies: 1 primary + secondaries; auto-failover via election.
- **Sharding / shard key?** Splitting data across servers; key should have high cardinality and even distribution (hashed complaintNo).
- **Difference updateOne vs replaceOne?** updateOne modifies fields with operators; replaceOne swaps the entire document.
- **Limitations of MongoDB?** No complex multi-table joins like SQL, data duplication with embedding, 16 MB document limit.
- **SQL vs NoSQL?** SQL: fixed schema, joins, ACID tables. NoSQL: flexible schema, horizontal scale, embedded docs.

# Evidence upload (new feature)
- **How are photos/documents stored?** The file is saved in the `uploads/<complaintId>/` folder; its name, path, type and size are stored inside the complaint's embedded `evidence[]` array.
- **Why not store the file inside MongoDB?** Documents are limited to 16 MB. Small files could use BSON binary; large files should use GridFS. For this project the folder + metadata approach is simple and fast. (Mention GridFS as future scope.)
- **How is evidence added later?** `updateOne` with `$push` and `$each` appends several evidence items to the existing array.
- **Where is the upload page?** Register Complaint (while filing) and Case Tracking > Evidence tab (add more later).
- **How do you store photos and documents?** With GridFS. It splits a file into 255 KB chunks stored in `fs.chunks`, with metadata in `fs.files`. A normal BSON document is limited to 16 MB, GridFS removes that limit. The complaint keeps only the `fileId` reference.
- **Why not store files on disk?** GridFS keeps files and data together, so backup, replication and sharding cover the files too.
